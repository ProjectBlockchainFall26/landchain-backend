// Forwards every request to the LandChain API on the droplet.
// It exists because some networks block the droplet's sslip.io hostname as "Dynamic DNS";
// workers.dev is reachable from those networks, and Cloudflare's side can reach sslip.io.
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const upstream = new URL(url.pathname + url.search, env.UPSTREAM);
    const headers = new Headers(request.headers);
    headers.delete("host");
    const ip = request.headers.get("cf-connecting-ip");
    if (ip) headers.set("x-forwarded-for", ip);
    const res = await fetch(upstream, {
      method: request.method,
      headers,
      body: ["GET", "HEAD", "OPTIONS"].includes(request.method) ? undefined : request.body,
      redirect: "manual",
    });
    // Rebuild the response: a passed-through bodiless OPTIONS reply comes back from the edge as 404.
    const body = [101, 204, 205, 304].includes(res.status) || request.method === "OPTIONS" ? null : res.body;
    return new Response(body, { status: res.status, statusText: res.statusText, headers: res.headers });
  },
};
