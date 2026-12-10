
export const demoScenarios = [
  {
    id: "DEMO-01",
    title: "Routine supplier delay",
    exposure: "45000.00",
    penalty: "15000.00",
    backup: "30000.00",
    confidence: 0.94,
    conflict: false
  },
  {
    id: "DEMO-02",
    title: "High-value procurement disruption",
    exposure: "925000.00",
    penalty: "225000.00",
    backup: "700000.00",
    confidence: 0.92,
    conflict: false
  },
  {
    id: "DEMO-03",
    title: "Conflicting delivery notices",
    exposure: "80000.00",
    penalty: "20000.00",
    backup: "60000.00",
    confidence: 0.72,
    conflict: true
  }
];

export function createDemoReport(
  scenario = demoScenarios[0]
) {
  return {
    incident_id: crypto.randomUUID(),

    status:
      Number(scenario.exposure) > 850000 ||
      scenario.confidence < 0.85
        ? "PAUSED_HITL_REQUIRED"
        : "COMPLETED",

    confidence_score: scenario.confidence,

    affected_pos: ["DEMO-PO-01"],

    financial_breakdown: {
      base_penalty: scenario.penalty,
      backup_cost: scenario.backup,
      total_exposure: scenario.exposure,
      currency: "INR"
    },

    recommended_plan: {
      all_shortages_covered: true,

      vendor_allocations: [
        {
          po_id: "DEMO-PO-01",
          sku: "DEMO-SKU",
          vendor_id: "DEMO-VENDOR",
          quantity: 100,
          unit_price_inr: String(
            1000 + Number(scenario.backup) / 100
          ),
          arrival_date: "2026-12-14",
          additional_cost_inr: scenario.backup
        }
      ]
    },

    citations: [
      {
        doc_name: "Demo-only sample agreement",
        section: "4.1",
        page: 1,
        quote:
          "Illustrative clause: damages apply after the agreed grace period."
      }
    ],

    conflict_alerts: scenario.conflict
      ? [
          {
            message:
              "Supplier email reports 2 days, but official notice reports 7 days.",
            resolution:
              "Use newer authoritative notice and require human review."
          }
        ]
      : [],

    metrics: {
      latency_ms: null,
      total_tokens: null,
      estimated_cost_usd: null
    },

    demo_title: scenario.title
  };
}
