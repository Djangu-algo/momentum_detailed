# Momentum Deceleration Detail Summary

Input: `/mnt/h/results_indicators__test_2_indicators__at__2026-03-25.gzip`

Rows loaded: 5,930,142
Tickers loaded: 2,123
Date range: 2000-01-03 to 2026-02-20

Reports:

- `H1_asymmetry_lead_time.md`
- `H2A_state_entry_forward_returns.md`
- `H2B_state_breakdown_forward_returns.md`
- `H2_compare_entry_vs_breakdown.md`
- `H3_group_breadth_watchout.md`
- `validation_summary_v2.md`

Artifacts:

- `data/decel_states.parquet`
- `data/group_breadth.parquet`
- `data/h1_per_ticker.parquet`
- `data/h1_by_group.parquet`
- `data/h2a_event_study.parquet`
- `data/h2b_event_study.parquet`
- `data/h3_group_watchout_event_study.parquet`
- `data/s2_states.parquet`

## H1 Group Summary

| level    | group                                          | n_tickers | n_matched_leads | median_of_ticker_median_lead | mean_of_ticker_mean_lead | pct_tickers_median_lead_ge5 |
| -------- | ---------------------------------------------- | --------- | --------------- | ---------------------------- | ------------------------ | --------------------------- |
| industry | Automobiles & Components                       | 31        | 489             | 8                            | 17.5891                  | 0.645161                    |
| industry | Banks                                          | 100       | 1788            | 6                            | 17.5913                  | 0.55                        |
| industry | Capital Goods                                  | 157       | 3205            | 6                            | 18.3656                  | 0.56051                     |
| industry | Commercial & Professional Services             | 90        | 1399            | 7                            | 18.2584                  | 0.577778                    |
| industry | Consumer Discretionary Distribution & Retail   | 87        | 1764            | 7                            | 18.9786                  | 0.701149                    |
| industry | Consumer Durables & Apparel                    | 65        | 1303            | 8.5                          | 18.7723                  | 0.738462                    |
| industry | Consumer Services                              | 85        | 1370            | 7.5                          | 17.5682                  | 0.635294                    |
| industry | Consumer Staples Distribution & Retail         | 27        | 489             | 5                            | 17.0608                  | 0.481481                    |
| industry | Energy                                         | 123       | 1998            | 8                            | 16.953                   | 0.634146                    |
| industry | Equity Real Estate Investment Trusts (REITs)   | 105       | 1727            | 7.5                          | 19.1591                  | 0.609524                    |
| industry | Financial Services                             | 105       | 1916            | 7                            | 18.6545                  | 0.67619                     |
| industry | Food Beverage & Tobacco                        | 62        | 1185            | 5                            | 16.8102                  | 0.483871                    |
| industry | Health Care Equipment & Services               | 125       | 2235            | 6                            | 18.1841                  | 0.592                       |
| industry | Household & Personal Products                  | 21        | 370             | 4                            | 15.3094                  | 0.380952                    |
| industry | Insurance                                      | 68        | 1534            | 6                            | 16.7779                  | 0.588235                    |
| industry | Materials                                      | 122       | 2267            | 6.5                          | 18.0716                  | 0.590164                    |
| industry | Media & Entertainment                          | 81        | 1087            | 5.75                         | 17.2385                  | 0.530864                    |
| industry | Pharmaceuticals, Biotechnology & Life Sciences | 96        | 1435            | 6.5                          | 17.2015                  | 0.5625                      |
| industry | Real Estate Management & Development           | 5         | 76              | 4                            | 12.4914                  | 0.4                         |
| industry | Semiconductors & Semiconductor Equipment       | 69        | 1681            | 10                           | 19.6737                  | 0.855072                    |
| industry | Software & Services                            | 110       | 1716            | 8.25                         | 17.6038                  | 0.636364                    |
| industry | Technology Hardware & Equipment                | 102       | 1907            | 7                            | 19.0494                  | 0.696078                    |
| industry | Telecommunication Services                     | 27        | 352             | 9                            | 20.2841                  | 0.62963                     |
| industry | Transportation                                 | 43        | 867             | 9                            | 18.9341                  | 0.744186                    |
| industry | Unknown                                        | 128       | 1295            | 9                            | 18.4613                  | 0.546875                    |
| industry | Utilities                                      | 89        | 1854            | 5.5                          | 17.4089                  | 0.561798                    |
| overall  | S&P 900                                        | 2123      | 37309           | 7                            | 18.0467                  | 0.610457                    |
| sector   | Communication Services                         | 109       | 1446            | 6                            | 17.9547                  | 0.550459                    |
| sector   | Consumer Discretionary                         | 275       | 4963            | 7.25                         | 18.1384                  | 0.665455                    |
| sector   | Consumer Staples                               | 115       | 2056            | 4.5                          | 16.4175                  | 0.46087                     |
| sector   | Energy                                         | 126       | 2012            | 8                            | 17.0785                  | 0.626984                    |
| sector   | Financials                                     | 280       | 5288            | 7                            | 17.84                    | 0.610714                    |
| sector   | Health Care                                    | 231       | 3725            | 6                            | 17.7524                  | 0.580087                    |
| sector   | Industrials                                    | 300       | 5514            | 7                            | 18.5011                  | 0.593333                    |
| sector   | Information Technology                         | 290       | 5347            | 9                            | 18.6575                  | 0.706897                    |
| sector   | Materials                                      | 122       | 2267            | 6.5                          | 18.0716                  | 0.590164                    |
| sector   | Real Estate                                    | 110       | 1803            | 6                            | 18.8445                  | 0.6                         |
| sector   | Unknown                                        | 74        | 1031            | 8.5                          | 18.8611                  | 0.594595                    |
| sector   | Utilities                                      | 91        | 1857            | 5.5                          | 17.5884                  | 0.56044                     |

## Pass Counts At 20d / 60d / 125d

| hypothesis | horizon | baseline      | groups | passes |
| ---------- | ------- | ------------- | ------ | ------ |
| H2A        | 20      | unconditional | 39     | 0      |
| H2B        | 20      | unconditional | 39     | 2      |
| H3         | 20      | unconditional | 38     | 1      |
| H2A        | 20      | date_matched  | 39     | 0      |
| H2B        | 20      | date_matched  | 39     | 0      |
| H3         | 20      | date_matched  | 38     | 0      |
| H2A        | 20      | s2_matched    | 39     | 0      |
| H2B        | 20      | s2_matched    | 39     | 0      |
| H3         | 20      | s2_matched    | 38     | 0      |
| H2A        | 60      | unconditional | 39     | 0      |
| H2B        | 60      | unconditional | 39     | 1      |
| H3         | 60      | unconditional | 38     | 0      |
| H2A        | 60      | date_matched  | 39     | 0      |
| H2B        | 60      | date_matched  | 39     | 0      |
| H3         | 60      | date_matched  | 38     | 0      |
| H2A        | 60      | s2_matched    | 39     | 0      |
| H2B        | 60      | s2_matched    | 39     | 0      |
| H3         | 60      | s2_matched    | 38     | 0      |
| H2A        | 125     | unconditional | 39     | 0      |
| H2B        | 125     | unconditional | 39     | 0      |
| H3         | 125     | unconditional | 38     | 0      |
| H2A        | 125     | date_matched  | 39     | 0      |
| H2B        | 125     | date_matched  | 39     | 0      |
| H3         | 125     | date_matched  | 38     | 0      |
| H2A        | 125     | s2_matched    | 39     | 0      |
| H2B        | 125     | s2_matched    | 39     | 0      |
| H3         | 125     | s2_matched    | 38     | 0      |
