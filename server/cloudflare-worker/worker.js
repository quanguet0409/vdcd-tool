/**
 * Cloudflare Worker — cron ngoài MIỄN PHÍ, gọi GitHub workflow_dispatch đúng giờ VN.
 * (Lớp trigger dự phòng khi schedule của GitHub bị trễ/bỏ.)
 *
 * Giờ cron (UTC):
 *   07:30 VN = 00:30 UTC  → attendance-checkin.yml
 *   18:00 VN = 11:00 UTC  → attendance-checkout.yml
 * Chạy T2–T7 = MON–SAT.
 * LƯU Ý: Cloudflare đánh số thứ theo kiểu Quartz (1=CN, 2=T2 … 7=T7) —
 *   nên "1-6" chỉ là CN–T6 (MẤT thứ 7!). Dùng tên MON-SAT cho khỏi nhầm.
 *
 * Deploy:
 *   npm i -g wrangler
 *   wrangler login
 *   cd server/cloudflare-worker
 *   wrangler secret put GH_TOKEN        # dán GitHub PAT (fine-grained, quyền Actions: read & write)
 *   wrangler deploy
 *
 * Test tay:  https://<worker>.workers.dev/?wf=attendance-checkin.yml
 */
export default {
  async scheduled(event, env, ctx) {
    const wf = String(event.cron).startsWith("30 0") ? "attendance-checkin.yml" : "attendance-checkout.yml";
    const ok = await dispatch(env, wf);
    console.log("cron", event.cron, "->", wf, ok ? "OK" : "FAIL");
  },

  async fetch(request, env) {
    const url = new URL(request.url);
    const wf = url.searchParams.get("wf") || "attendance-checkin.yml";
    if (!["attendance-checkin.yml", "attendance-checkout.yml"].includes(wf)) {
      return new Response("wf must be attendance-checkin.yml or attendance-checkout.yml", { status: 400 });
    }
    const ok = await dispatch(env, wf);
    return new Response(ok ? "dispatched " + wf : "dispatch failed", { status: ok ? 200 : 502 });
  },
};

async function dispatch(env, wf) {
  const repo = env.GH_REPO || "quanguet0409/vdcd-tool";
  const r = await fetch(
    `https://api.github.com/repos/${repo}/actions/workflows/${wf}/dispatches`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${env.GH_TOKEN}`,
        Accept: "application/vnd.github+json",
        "Content-Type": "application/json",
        "User-Agent": "MyVDCD-cf-cron",
      },
      body: JSON.stringify({ ref: "main" }),
    }
  );
  return r.status === 204;
}
