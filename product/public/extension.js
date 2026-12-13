// Generated from product/validation/extension/results.json by views.py.
export default {
  "title": "Does matching the flight schedule change the model verdict?",
  "answer": "With dates, destinations and time bands balanced, pooling lost 6.85 to 9.49 verified delays per 100 alerts in all four groups. Under airport quotas, all four intervals include zero. Neither quarter resolves a geographic difference.",
  "metric": "Challenger minus incumbent delays found per 100 slots",
  "unit": "",
  "digits": 2,
  "method": "Match date, destination and local three-hour departure band before ranking. Each group gets the same daily alert budget. Keep January scores frozen through Q2 and Q3 2025. Compare pooling to origin quotas. Intervals resample paired seven-day blocks.",
  "boundary": "Matching aligns schedules. Carriers, route lengths and airports still differ. Delays are observed outcomes in a replay, not effects of sending an alert.",
  "source": "US DOT Bureau of Transportation Statistics · April to September 2025",
  "sourceUrl": "https://www.transtats.bts.gov/ONTIME/",
  "key": "flight",
  "tag": "Two quarters",
  "teaser": "Balance the schedules and the apparent gap between airport groups nearly disappears.",
  "action": "Match flights",
  "filter": "Measure",
  "code": "https://github.com/limingrui679-design/flight-model-rollout/tree/main/product/validation/extension",
  "views": [
    {
      "name": "Matched alerts",
      "note": "Both groups have identical candidate counts by date, destination and time band. Negative values favor the original model. Intervals resample whole weeks.",
      "rows": [
        [
          "Q2 original 6 pooled",
          -7.93,
          "3,215 slots, 95% interval -10.18 to -5.82"
        ],
        [
          "Q2 original 6 quota",
          -1.62,
          "3,215 slots, 95% interval -4.74 to +1.10"
        ],
        [
          "Q2 new 3 pooled",
          -9.49,
          "3,215 slots, 95% interval -12.96 to -6.21"
        ],
        [
          "Q2 new 3 quota",
          -0.44,
          "3,215 slots, 95% interval -2.70 to +1.77"
        ],
        [
          "Q3 original 6 pooled",
          -7.23,
          "3,224 slots, 95% interval -9.85 to -4.52"
        ],
        [
          "Q3 original 6 quota",
          -1.83,
          "3,224 slots, 95% interval -4.05 to +0.44"
        ],
        [
          "Q3 new 3 pooled",
          -6.85,
          "3,224 slots, 95% interval -12.29 to -0.90"
        ],
        [
          "Q3 new 3 quota",
          0.09,
          "3,224 slots, 95% interval -3.08 to +3.59"
        ]
      ],
      "metric": "Challenger minus incumbent delays found per 100 slots",
      "unit": "",
      "digits": 2
    },
    {
      "name": "Pooled · group gap",
      "note": "Subtract the original group’s change from the new group’s change. A positive gap can occur even if both groups lost alerts.",
      "rows": [
        [
          "Q2 · All routes",
          3.99631,
          "Original group -15.06, new group -11.06",
          [
            0.6682,
            7.38088
          ]
        ],
        [
          "Q2 · Matched",
          -1.55521,
          "Original group -7.93, new group -9.49",
          [
            -4.7946,
            1.55815
          ]
        ],
        [
          "Q3 · All routes",
          4.27675,
          "Original group -11.30, new group -7.03",
          [
            -0.11217,
            9.06725
          ]
        ],
        [
          "Q3 · Matched",
          0.37221,
          "Original group -7.23, new group -6.85",
          [
            -4.78678,
            5.70173
          ]
        ]
      ],
      "metric": "Gap in model effects per 100 alerts",
      "unit": "",
      "digits": 2
    },
    {
      "name": "Quota · group gap",
      "note": "Subtract the original group’s change from the new group’s change. A positive gap can occur even if both groups lost alerts.",
      "rows": [
        [
          "Q2 · All routes",
          -0.03131,
          "Original group -0.65, new group -0.68",
          [
            -2.10354,
            2.05148
          ]
        ],
        [
          "Q2 · Matched",
          1.18196,
          "Original group -1.62, new group -0.44",
          [
            -1.81196,
            4.49655
          ]
        ],
        [
          "Q3 · All routes",
          1.51289,
          "Original group -1.10, new group +0.41",
          [
            -1.72371,
            4.58998
          ]
        ],
        [
          "Q3 · Matched",
          1.92308,
          "Original group -1.83, new group +0.09",
          [
            -1.11359,
            4.82416
          ]
        ]
      ],
      "metric": "Gap in model effects per 100 alerts",
      "unit": "",
      "digits": 2
    },
    {
      "name": "Q2 · matching choices",
      "note": "Run four additional hash seeds and vary only the departure band at seed zero. Changes of sign caution against a geographic explanation.",
      "rows": [
        [
          "3 h · seed 0",
          -1.55521,
          "3,215 slots per group and 32,587 candidates"
        ],
        [
          "3 h · seed 1",
          -0.68429,
          "3,215 slots per group and 32,587 candidates"
        ],
        [
          "3 h · seed 2",
          -0.83981,
          "3,215 slots per group and 32,587 candidates"
        ],
        [
          "3 h · seed 3",
          -0.80871,
          "3,215 slots per group and 32,587 candidates"
        ],
        [
          "3 h · seed 4",
          0.06221,
          "3,215 slots per group and 32,587 candidates"
        ],
        [
          "1 h · seed 0",
          -0.65382,
          "2,906 slots per group and 29,440 candidates"
        ],
        [
          "6 h · seed 0",
          -0.66526,
          "3,307 slots per group and 33,452 candidates"
        ]
      ],
      "metric": "Pooled gap per 100 alerts",
      "unit": "",
      "digits": 2
    },
    {
      "name": "Q3 · matching choices",
      "note": "Run four additional hash seeds and vary only the departure band at seed zero. Changes of sign caution against a geographic explanation.",
      "rows": [
        [
          "3 h · seed 0",
          0.37221,
          "3,224 slots per group and 32,729 candidates"
        ],
        [
          "3 h · seed 1",
          -0.03102,
          "3,224 slots per group and 32,729 candidates"
        ],
        [
          "3 h · seed 2",
          0.7134,
          "3,224 slots per group and 32,729 candidates"
        ],
        [
          "3 h · seed 3",
          0.27916,
          "3,224 slots per group and 32,729 candidates"
        ],
        [
          "3 h · seed 4",
          0.96154,
          "3,224 slots per group and 32,729 candidates"
        ],
        [
          "1 h · seed 0",
          -0.61017,
          "2,950 slots per group and 29,922 candidates"
        ],
        [
          "6 h · seed 0",
          1.11278,
          "3,325 slots per group and 33,703 candidates"
        ]
      ],
      "metric": "Pooled gap per 100 alerts",
      "unit": "",
      "digits": 2
    }
  ]
};
