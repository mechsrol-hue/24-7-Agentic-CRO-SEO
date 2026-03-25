"""
Cloudflare Worker — Edge A/B Test Injector (JavaScript)

This worker runs at the network edge (sub-millisecond) and:
1. Calls the Python backend `/api/decision/{experiment_id}` to get the active variant
2. Injects a lightweight JS snippet into the page to swap HTML elements per variant
3. Tracks conversion events and posts them back to `/api/track-conversion`

Deploy with:
  wrangler deploy
"""

const backendUrl = typeof BACKEND_URL !== "undefined" ? BACKEND_URL : "http://localhost:8000";

addEventListener("fetch", event => {
  event.respondWith(handleRequest(event.request));
});

async function handleRequest(request) {
  const url = new URL(request.url);
  const experimentId = url.searchParams.get("exp") || "default";
  const userId = request.headers.get("CF-Connecting-IP") || "anon";

  // 1. Ask Bandit Engine which variant to serve
  let variant = 0;
  try {
    const resp = await fetch(`${backendUrl}/api/decision/${experimentId}`, {
      method: "GET",
      headers: { "Content-Type": "application/json" }
    });
    const data = await resp.json();
    variant = data.serve_variant ?? 0;
  } catch (e) {
    console.error("Bandit Engine unreachable, defaulting to variant 0", e);
  }

  // 2. Fetch the origin page
  const originResponse = await fetch(request);
  let html = await originResponse.text();

  // 3. Inject the variant swap + conversion tracking script
  const injectedScript = `
<script data-agent="autonomous-cro">
  (function() {
    const variant = ${variant};
    document.documentElement.setAttribute("data-variant", variant);
    console.log("[CRO Agent] Serving variant " + variant);

    // Swap CTA text based on variant
    const ctaElements = document.querySelectorAll("[data-cro-cta]");
    const variantCTAs = {
      0: "Get Started Free",
      1: "Start Optimizing Now →",
      2: "Claim Your Free Audit"
    };
    ctaElements.forEach(el => {
      if (variantCTAs[variant]) el.textContent = variantCTAs[variant];
    });

    // Track conversions on CTA click
    ctaElements.forEach(el => {
      el.addEventListener("click", function() {
        fetch("${backendUrl}/api/track-conversion", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            experiment_id: "${experimentId}",
            variant_id: variant,
            conversion_event: true
          })
        });
      });
    });
  })();
</script>`;

  // 4. Inject before </body>
  html = html.replace("</body>", injectedScript + "</body>");

  return new Response(html, {
    headers: {
      "content-type": "text/html;charset=UTF-8",
      "x-cro-variant": String(variant)
    }
  });
}
