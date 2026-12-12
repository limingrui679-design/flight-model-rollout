module.exports = async ({ rec, click, choose, l, fill, delay, dl, A, view }) => {
  await click("reveal");
  let r = (await dl()).results;
  A.deepEqual(
    [r.delta, r.low, r.high, r.alternative.delta, r.policy.hits, r.slots],
    [258, 209, 295, -52, 1716, 6331],
  );
  await view("rollout");
  await click("allocation", "pooled");
  A.equal((await dl()).metrics.Outcome, "Hidden");
  await click("reveal");
  r = (await dl()).results;
  A.deepEqual([r.delta, r.low, r.high], [-52, -133, -12]);
  await click("port", "JFK");
  await click("share", 25);
  await choose("mode", "staged");
  await choose("period", "2025-01");
  await fill("input[data-a=rollback]", "2025-01-01");
  await delay();
  await click("reveal");
  A.equal((await dl()).results.delta, 0);
  await click("_tab", "calibration");
  await view("calibration revealed");
  await click("_tab", "release");
  await click("_reset");
  await click("weight", 150);
  await click("reveal");
  await click("_tab", "audit");
  await choose("filter", "ORD");
  await click("side", "removed");
  await view("audit revealed");
  rec.benchmark = [258, -52];
};
