// Scoring for the web page calculator.
// The THRESHOLDS are not written here: they come from the Python knowledge base
// (python cli.py export -> kpops_data.js -> D.rules). This file only applies them,
// exactly like inference_layer.py. test_integration.py checks that both give the
// same result for every child in the dataset.

(function (root) {
  const VITALS = [["spo2", "SpO2", "%"], ["hr", "Pulse", "bpm"], ["rr", "Respiratory rate", "/min"],
                  ["sbp", "Systolic BP", "mmHg"], ["temp_c", "Temperature", "°C"]];
  const STATUS = { 0: "NORMAL", 1: "AT RISK", 2: "DANGEROUS" };
  const missing = v => v === null || v === undefined || v === "" || Number.isNaN(v);

  function ageBand(age) {
    if (age < 1) return "1-12 months";
    if (age < 2) return "12-24 months";
    if (age < 5) return "2-4 years";
    if (age <= 12) return "5-12 years";
    return "13-16 years";
  }

  function priority(total, priorities) {
    return priorities.find(p => total >= p.min);
  }

  // v = {age, spo2, hr, rr, sbp, temp_c, avpu, breathing, instinct, other}
  function scoreChild(v, rules, priorities) {
    const errors = [];
    if (missing(v.age)) errors.push("Enter the age.");
    for (const [k, [lo, hi]] of Object.entries(rules.valid)) {
      if (!missing(v[k]) && (v[k] < lo || v[k] > hi)) errors.push(`${k} = ${v[k]} is not plausible (${lo}–${hi}).`);
    }
    if (errors.length) return { errors };

    const age = Math.trunc(v.age);
    const band = ageBand(age);
    const items = VITALS.map(([key, name, unit]) => {
      const x = v[key];
      if (missing(x)) return { key, name, unit, value: null, points: null, status: "NOT MEASURED" };
      let pts;
      if (key === "spo2") {
        pts = x < rules.spo2_red ? 2 : x <= rules.spo2_green ? 1 : 0;
      } else {
        const [redLo, gLo, gHi, redHi] = rules.age_bands[band][key];
        pts = (x < redLo || x > redHi) ? 2 : (x < gLo || x > gHi) ? 1 : 0;
      }
      return { key, name, unit, value: x, points: pts, status: STATUS[pts] };
    });
    const obs = [
      ["breathing", "Breathing", missing(v.breathing) ? null : Number(v.breathing)],
      ["avpu", "AVPU", missing(v.avpu) ? null : rules.avpu[String(v.avpu).toUpperCase()]],
      ["instinct", "Health worker's instinct", missing(v.instinct) ? null : Number(v.instinct)],
      ["other", "Other (history, risk)", missing(v.other) ? null : Number(v.other)],
    ].map(([key, name, pts]) => ({ key, name, value: pts, points: pts, status: pts === null ? "NOT MEASURED" : STATUS[pts] }));

    const all = items.concat(obs);
    const total = all.reduce((s, i) => s + (i.points ?? 0), 0);
    const measured = items.filter(i => i.points !== null);
    const missingVitals = items.filter(i => i.points === null).map(i => i.name);

    const flags = all.filter(i => i.points === 1 || i.points === 2)
                     .map(i => `${i.name}: ${i.status}${i.unit ? ` (${i.value} ${i.unit})` : ""}`);
    let adjusted = null;
    if (missingVitals.length) {
      const extra = [];
      if (measured.length >= rules.min_vitals_for_adjusted) {
        const vitalPts = measured.reduce((s, i) => s + i.points, 0);
        const scaled = Math.ceil(Number((vitalPts / (2 * measured.length) * 2 * rules.vitals_in_data).toFixed(6)));
        adjusted = total - vitalPts + scaled;
        if (priority(adjusted, priorities).band !== priority(total, priorities).band) {
          extra.push(`POSSIBLY UNDERESTIMATED: adjusted score ${adjusted} -> band ${priority(adjusted, priorities).band}`);
        }
      } else {
        extra.push("TAKE VITALS FIRST: too few vitals for a reliable score");
      }
      flags.unshift(`VITALS INCOMPLETE (${measured.length}/${rules.vitals_in_data} measured, missing: ${missingVitals.join(", ")})`, ...extra);
    }
    return { age, band, items, obs, total, max: 2 * all.filter(i => i.points !== null).length,
             measured: measured.length, adjusted, priority: priority(total, priorities), flags };
  }

  root.KPOPS = { scoreChild, ageBand, VITALS };
})(typeof window !== "undefined" ? window : globalThis);
