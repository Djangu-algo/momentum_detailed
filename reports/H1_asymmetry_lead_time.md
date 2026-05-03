# H1 Asymmetric Degradation Lead Time

Ticker-level test: when the high/upper-envelope slope rolls over, does the
close/central slope follow within the next 60 trading days? If the input has
precomputed Theil-Sen features, H1 uses `ts_upper_slope_delta_20` leading
`ts_slope_delta_20`; otherwise it falls back to the old EMA-distance slopes.

Positive lead means highs decelerated before closes. This report aggregates the
per-ticker result by overall, sector, and industry.

## Group Summary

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

## Ticker Detail

Full ticker-level detail is in `data/h1_per_ticker.parquet`.

| ticker     | sector                 | industry                                     | n_high_cross | n_matched_leads | feature_mode   | median_lead_days | mean_lead_days | p25_lead_days | p75_lead_days |
| ---------- | ---------------------- | -------------------------------------------- | ------------ | --------------- | -------------- | ---------------- | -------------- | ------------- | ------------- |
| NVDA       | Information Technology | Semiconductors & Semiconductor Equipment     | 118          | 67              | precomputed_ts | 10               | 17.403         | 3             | 28            |
| HUM        | Health Care            | Health Care Equipment & Services             | 109          | 66              | precomputed_ts | 5.5              | 15.7424        | 2             | 26            |
| AEO        | Consumer Discretionary | Consumer Discretionary Distribution & Retail | 100          | 65              | precomputed_ts | 17               | 21.6308        | 3             | 37            |
| AMD        | Information Technology | Semiconductors & Semiconductor Equipment     | 109          | 63              | precomputed_ts | 6                | 19.1587        | 2             | 38.5          |
| FCX        | Materials              | Materials                                    | 101          | 62              | precomputed_ts | 5                | 14.7742        | 1             | 24.25         |
| AIG        | Financials             | Insurance                                    | 98           | 62              | precomputed_ts | 9                | 17.2258        | 3             | 30.25         |
| TER        | Information Technology | Semiconductors & Semiconductor Equipment     | 98           | 60              | precomputed_ts | 6.5              | 17.7333        | 2             | 35.25         |
| MU         | Information Technology | Semiconductors & Semiconductor Equipment     | 99           | 59              | precomputed_ts | 17               | 23.4237        | 2             | 46.5          |
| AGCO       | Industrials            | Capital Goods                                | 92           | 59              | precomputed_ts | 6                | 18.4407        | 1             | 36.5          |
| ROK        | Industrials            | Capital Goods                                | 90           | 56              | precomputed_ts | 8                | 18.8929        | 2             | 32.25         |
| IPG-202511 | Unknown                | Unknown                                      | 90           | 55              | precomputed_ts | 14               | 25.2545        | 4             | 45.5          |
| LRCX       | Information Technology | Semiconductors & Semiconductor Equipment     | 97           | 55              | precomputed_ts | 8                | 20.0364        | 3             | 34.5          |
| FITB       | Financials             | Banks                                        | 90           | 55              | precomputed_ts | 25               | 23             | 3             | 39.5          |
| EQR        | Real Estate            | Equity Real Estate Investment Trusts (REITs) | 88           | 55              | precomputed_ts | 15               | 21.8545        | 2             | 43            |
| CDNS       | Information Technology | Software & Services                          | 93           | 55              | precomputed_ts | 5                | 14.8909        | 2             | 29            |
| CMI        | Industrials            | Capital Goods                                | 94           | 54              | precomputed_ts | 10               | 21.037         | 1.25          | 42.5          |
| UDR        | Real Estate            | Equity Real Estate Investment Trusts (REITs) | 89           | 54              | precomputed_ts | 12.5             | 19.3333        | 2             | 36.25         |
| DLTR       | Consumer Staples       | Consumer Staples Distribution & Retail       | 91           | 54              | precomputed_ts | 8.5              | 17.5926        | 2.25          | 31.75         |
| APA        | Energy                 | Energy                                       | 98           | 54              | precomputed_ts | 8.5              | 18.4815        | 3             | 34.75         |
| LPX        | Materials              | Materials                                    | 96           | 54              | precomputed_ts | 21.5             | 22.3333        | 2             | 38            |
| URI        | Industrials            | Capital Goods                                | 96           | 54              | precomputed_ts | 9.5              | 18.4815        | 2.25          | 29.25         |
| WDC        | Information Technology | Technology Hardware & Equipment              | 84           | 53              | precomputed_ts | 6                | 12.7358        | 3             | 21            |
| NTAP       | Information Technology | Technology Hardware & Equipment              | 101          | 53              | precomputed_ts | 6                | 16.2453        | 2             | 28            |
| SLM        | Financials             | Financial Services                           | 96           | 53              | precomputed_ts | 7                | 16.6226        | 2             | 31            |
| ARW        | Information Technology | Technology Hardware & Equipment              | 88           | 52              | precomputed_ts | 37               | 29.1346        | 7             | 46.25         |
| TXN        | Information Technology | Semiconductors & Semiconductor Equipment     | 85           | 52              | precomputed_ts | 5.5              | 17.9231        | 1             | 37.5          |
| X-202506   | Unknown                | Unknown                                      | 95           | 52              | precomputed_ts | 5                | 16.4615        | 2             | 25            |
| R          | Industrials            | Transportation                               | 89           | 52              | precomputed_ts | 6                | 17.7885        | 1.75          | 38            |
| NDSN       | Industrials            | Capital Goods                                | 92           | 52              | precomputed_ts | 8.5              | 24.0385        | 1.75          | 48            |
| MCK        | Health Care            | Health Care Equipment & Services             | 79           | 52              | precomputed_ts | 10               | 19             | 1             | 32.5          |
| STE        | Health Care            | Health Care Equipment & Services             | 92           | 52              | precomputed_ts | 7.5              | 20.9808        | 2             | 41.5          |
| CPB        | Consumer Staples       | Food Beverage & Tobacco                      | 84           | 51              | precomputed_ts | 5                | 16.5098        | 2             | 35.5          |
| OXY        | Energy                 | Energy                                       | 93           | 51              | precomputed_ts | 6                | 16.451         | 2             | 26.5          |
| WAB        | Industrials            | Capital Goods                                | 80           | 51              | precomputed_ts | 5                | 16.4706        | 2             | 34.5          |
| EG         | Financials             | Insurance                                    | 88           | 51              | precomputed_ts | 25               | 26.2549        | 3             | 51.5          |
| KLAC       | Information Technology | Semiconductors & Semiconductor Equipment     | 102          | 51              | precomputed_ts | 6                | 15.098         | 2             | 24.5          |
| AME        | Industrials            | Capital Goods                                | 87           | 51              | precomputed_ts | 4                | 16.4118        | 1             | 30.5          |
| PTC        | Information Technology | Software & Services                          | 91           | 51              | precomputed_ts | 25               | 24.1373        | 5.5           | 40.5          |
| ADM        | Consumer Staples       | Food Beverage & Tobacco                      | 82           | 50              | precomputed_ts | 5                | 13.96          | 2             | 26            |
| GEN        | Information Technology | Software & Services                          | 90           | 50              | precomputed_ts | 4.5              | 18.06          | 2             | 39.75         |
