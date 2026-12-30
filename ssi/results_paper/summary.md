# Results of the tests

## Test environment

Date: 2026-12-28 21:35

**Machine and versions**

| item | value |
|---|---|
| CPU | 12th Gen Intel(R) Core(TM) i7-12700H, 4 cores |
| RAM | 7.7 GB |
| Linux kernel | 6.8.0-50-generic |
| Docker | 27.4.0 |
| ACA-Py | 1.6.3 |
| VON Network | commit 362e193 |
| SmartMed | commit f8d1d13 |
| Fabric | v2.5.12 |
| Fabric BatchTimeout | 2s |
| Fabric MaxMessageCount | 10 |
| Keycloak | 21.1.2 |
| Access token lifetime | 300 s |


## Rounds - The three rounds together

Date: 2026-12-28 21:35

**Checks**

| test | expected | result | outcome |
|---|---|---|---|
| round 1, checks passed | 52 | 52 | PASS |
| round 2, checks passed | 52 | 52 | PASS |
| round 3, checks passed | 52 | 52 | PASS |

**The rounds compared**

| test | table | what | unit | round 1 | round 2 | round 3 | mean | 95% CI (+/-) | max - min |
|---|---|---|---|---|---|---|---|---|---|
| T1 | One part switched off at a time | one Indy node of 4 | works again after (s) | 3.0 | 3.0 | 3.0 | 3.0 | 0.0 | 0% |
| T1 | One part switched off at a time | all the Indy nodes | works again after (s) | 8.0 | 8.0 | 8.0 | 8.0 | 0.0 | 0% |
| T1 | One part switched off at a time | revocation service | works again after (s) | 3.0 | 3.0 | 3.0 | 3.0 | 0.0 | 0% |
| T1 | One part switched off at a time | Verifier agent | works again after (s) | 5.0 | 5.0 | 5.0 | 5.0 | 0.0 | 0% |
| T1 | One part switched off at a time | Fabric peer of Org2 | works again after (s) | 3.0 | 3.0 | 3.0 | 3.0 | 0.0 | 0% |
| T1 | One part switched off at a time | Fabric orderer | works again after (s) | 8.0 | 8.0 | 10.0 | 8.67 | 2.87 | 23% |
| T1 | One part switched off at a time | bridge | works again after (s) | 7.0 | 7.0 | 7.0 | 7.0 | 0.0 | 0% |
| T1 | One part switched off at a time | Keycloak | works again after (s) | 14.0 | 12.0 | 12.0 | 12.67 | 2.87 | 16% |
| T2 | One complete login | request | mean (ms) | 11.6 | 10.7 | 10.3 | 10.87 | 1.65 | 12% |
| T2 | One complete login | proof | mean (ms) | 203.0 | 192.0 | 189.0 | 194.67 | 18.31 | 7% |
| T2 | One complete login | token | mean (ms) | 52.0 | 48.0 | 48.0 | 49.33 | 5.74 | 8% |
| T2 | One complete login | message | mean (ms) | 5.8 | 5.2 | 5.3 | 5.43 | 0.8 | 11% |
| T2 | One complete login | smartmed | mean (ms) | 2107.0 | 2094.0 | 2094.0 | 2098.33 | 18.65 | 1% |
| T2 | One complete login | total | mean (ms) | 2379.0 | 2350.0 | 2347.0 | 2358.67 | 43.91 | 1% |
| T2 | Single parts | proof, license that cannot be revoked | mean (ms) | 125.0 | 105.0 | 103.0 | 111.0 | 30.22 | 20% |
| T2 | Single parts | proof, license checked for revocation | mean (ms) | 223.0 | 210.0 | 197.0 | 210.0 | 32.3 | 12% |
| T2 | Single parts | token with a password (before the SSI) | mean (ms) | 22.0 | 25.0 | 22.0 | 23.0 | 4.3 | 13% |
| T2 | Single parts | smart contract, only read (query) | mean (ms) | 53.0 | 53.0 | 50.0 | 52.0 | 4.3 | 6% |
| T2 | Single parts | smart contract, written in a block (bridge) | mean (ms) | 2083.0 | 2074.0 | 2069.0 | 2075.33 | 17.63 | 1% |
| T3 | Complete logins, each doctor with his Holder | 1 together | per second | 0.42 | 0.42 | 0.42 | 0.42 | 0.0 | 0% |
| T3 | Complete logins, each doctor with his Holder | 1 together | mean (ms) | 2384.0 | 2369.0 | 2361.0 | 2371.33 | 29.01 | 1% |
| T3 | Complete logins, each doctor with his Holder | 1 together | CPU | 13.0 | 12.0 | 12.0 | 12.33 | 1.43 | 8% |
| T3 | Complete logins, each doctor with his Holder | 2 together | per second | 0.8 | 0.83 | 0.83 | 0.82 | 0.04 | 4% |
| T3 | Complete logins, each doctor with his Holder | 2 together | mean (ms) | 2412.0 | 2404.0 | 2398.0 | 2404.67 | 17.45 | 1% |
| T3 | Complete logins, each doctor with his Holder | 2 together | CPU | 16.0 | 16.0 | 17.0 | 16.33 | 1.43 | 6% |
| T3 | Complete logins, each doctor with his Holder | 5 together | per second | 1.83 | 1.92 | 1.83 | 1.86 | 0.13 | 5% |
| T3 | Complete logins, each doctor with his Holder | 5 together | mean (ms) | 2712.0 | 2679.0 | 2710.0 | 2700.33 | 45.97 | 1% |
| T3 | Complete logins, each doctor with his Holder | 5 together | CPU | 27.0 | 26.0 | 27.0 | 26.67 | 1.43 | 4% |
| T3 | Complete logins, each doctor with his Holder | 10 together | per second | 7.5 | 7.33 | 7.33 | 7.39 | 0.24 | 2% |
| T3 | Complete logins, each doctor with his Holder | 10 together | mean (ms) | 1356.0 | 1359.0 | 1359.0 | 1358.0 | 4.3 | 0% |
| T3 | Complete logins, each doctor with his Holder | 10 together | CPU | 77.0 | 78.0 | 77.0 | 77.33 | 1.43 | 1% |
| T3 | Complete logins, each doctor with his Holder | 20 together | per second | 7.67 | 7.33 | 7.33 | 7.44 | 0.49 | 5% |
| T3 | Complete logins, each doctor with his Holder | 20 together | mean (ms) | 2634.0 | 2760.0 | 2696.0 | 2696.67 | 156.52 | 5% |
| T3 | Complete logins, each doctor with his Holder | 20 together | CPU | 82.0 | 81.0 | 80.0 | 81.0 | 2.48 | 2% |
| T3 | Only the decision, with a token already given | 1 together | per second | 0.48 | 0.48 | 0.48 | 0.48 | 0.0 | 0% |
| T3 | Only the decision, with a token already given | 1 together | mean (ms) | 2080.0 | 2086.0 | 2081.0 | 2082.33 | 7.99 | 0% |
| T3 | Only the decision, with a token already given | 1 together | CPU | 9.0 | 11.0 | 9.0 | 9.67 | 2.87 | 21% |
| T3 | Only the decision, with a token already given | 2 together | per second | 0.97 | 0.97 | 0.97 | 0.97 | 0.0 | 0% |
| T3 | Only the decision, with a token already given | 2 together | mean (ms) | 2095.0 | 2091.0 | 2090.0 | 2092.0 | 6.57 | 0% |
| T3 | Only the decision, with a token already given | 2 together | CPU | 12.0 | 11.0 | 10.0 | 11.0 | 2.48 | 18% |
| T3 | Only the decision, with a token already given | 5 together | per second | 2.33 | 2.33 | 2.33 | 2.33 | 0.0 | 0% |
| T3 | Only the decision, with a token already given | 5 together | mean (ms) | 2137.0 | 2133.0 | 2131.0 | 2133.67 | 7.59 | 0% |
| T3 | Only the decision, with a token already given | 5 together | CPU | 14.0 | 14.0 | 14.0 | 14.0 | 0.0 | 0% |
| T3 | Only the decision, with a token already given | 10 together | per second | 32.2 | 33.0 | 34.33 | 33.18 | 2.67 | 6% |
| T3 | Only the decision, with a token already given | 10 together | mean (ms) | 311.0 | 302.0 | 291.0 | 301.33 | 24.88 | 7% |
| T3 | Only the decision, with a token already given | 10 together | CPU | 84.0 | 85.0 | 86.0 | 85.0 | 2.48 | 2% |
| T3 | Only the decision, with a token already given | 20 together | per second | 36.53 | 35.85 | 37.2 | 36.53 | 1.68 | 4% |
| T3 | Only the decision, with a token already given | 20 together | mean (ms) | 546.0 | 557.0 | 538.0 | 547.0 | 23.7 | 3% |
| T3 | Only the decision, with a token already given | 20 together | CPU | 96.0 | 97.0 | 97.0 | 96.67 | 1.43 | 1% |
| T5 | Times of the revocation | issue a license | mean (ms) | 195.0 | 182.0 | 193.0 | 190.0 | 17.39 | 7% |
| T5 | Times of the revocation | revoke and publish on the ledger | mean (ms) | 2312.0 | 2348.0 | 2338.0 | 2332.67 | 46.17 | 2% |
| T5 | Times of the revocation | login refused after the revocation | mean (ms) | 241.0 | 219.0 | 223.0 | 227.67 | 29.11 | 10% |


## T7 - Shorter waits of Fabric

Date: 2026-12-28 20:14

**Checks**

| test | expected | result | outcome |
|---|---|---|---|
| wait written on the channel, 2s | 2s | 2s | PASS |
| logins that ended well, 2s | 20 | 20 | PASS |
| wait written on the channel, 1s | 1s | 1s | PASS |
| logins that ended well, 1s | 20 | 20 | PASS |
| wait written on the channel, 500ms | 500ms | 500ms | PASS |
| logins that ended well, 500ms | 20 | 20 | PASS |
| wait written on the channel, 250ms | 250ms | 250ms | PASS |
| logins that ended well, 250ms | 20 | 20 | PASS |
| errors with 5 apps | 0 | 0 | PASS |
| wait written on the channel, at the end | 2s | 2s | PASS |

**One login, for each wait**

| wait | n | mean (ms) | sd | 95% CI (+/-) | SSI + Keycloak (ms) | SmartMed (ms) | SSI share | predicted (ms) | difference |
|---|---|---|---|---|---|---|---|---|---|
| 2s | 20 | 2350 | 20.0 | 9.3 | 255 | 2095 | 11% | 2350 | +0.0% |
| 1s | 20 | 1333 | 24 | 11.4 | 244 | 1089 | 18% | 1350 | -1.3% |
| 500ms | 20 | 833 | 19.3 | 9.0 | 242 | 590 | 29% | 850 | -2.0% |
| 250ms | 20 | 573 | 21 | 10.0 | 238 | 335 | 42% | 600 | -4.5% |

**Five apps together, for each wait**

| wait | requests | errors | per second | mean (ms) | p95 | blocks | decisions in a block | KB for each decision |
|---|---|---|---|---|---|---|---|---|
| 2s | 70 | 0 | 2.32 | 2150 | 2178 | 14 | 5.0 | 4.2 |
| 1s | 135 | 0 | 4.37 | 1145 | 1184 | 27 | 5.0 | 4.2 |
| 500ms | 240 | 0 | 7.86 | 636 | 654 | 48 | 5.0 | 4.2 |
| 250ms | 395 | 0 | 13.04 | 383 | 403 | 79 | 5.0 | 4.2 |


## T8 - Read, send or write?

Date: 2026-12-28 20:18

**Checks**

| test | expected | result | outcome |
|---|---|---|---|
| read: answers that say yes | 2000 | 2000 | PASS |
| read: transactions on the blockchain | 0 | 0 | PASS |
| send: answers that say yes | 2000 | 2000 | PASS |
| send: transactions on the blockchain | 2005 | 2005 | PASS |
| write: answers that say yes | 60 | 60 | PASS |
| write: transactions on the blockchain | 61 | 61 | PASS |

**Three ways to ask the smart contract**

| way | measured at | n | mean (ms) | sd | 95% CI (+/-) | median | p95 |
|---|---|---|---|---|---|---|---|
| only read | Fabric | 1000 | 1.4 | 0.3 | 0.0 | 1.3 | 2.1 |
| only read | bridge | 1000 | 1.9 | 0.4 | 0.0 | 1.7 | 2.7 |
| only read | SmartMed | 1000 | 12.1 | 1.7 | 0.1 | 11.6 | 15.2 |
| sent, no wait for the block | Fabric | 1000 | 5.2 | 1.8 | 0.1 | 4.5 | 9.0 |
| sent, no wait for the block | bridge | 1000 | 6.0 | 2.0 | 0.1 | 5.3 | 10.0 |
| sent, no wait for the block | SmartMed | 1000 | 16.0 | 3.2 | 0.2 | 15.4 | 20 |
| written in a block | Fabric | 30 | 2019 | 5.9 | 2.2 | 2018 | 2030 |
| written in a block | bridge | 30 | 2020 | 5.8 | 2.2 | 2020 | 2031 |
| written in a block | SmartMed | 30 | 2030 | 6.7 | 2.5 | 2028 | 2043 |

- the article of the colleagues says about 13 ms, with 1000 requests in a row on the same test network
- only read: SmartMed answers in 11.6 ms (median), Fabric alone in 1.3 ms
- sent, no wait for the block: SmartMed answers in 15.4 ms (median), Fabric alone in 4.5 ms
- written in a block: SmartMed answers in 2028 ms (median), Fabric alone in 2018 ms

## T9 - Random arrivals

Date: 2026-12-28 20:40

**Checks**

| test | expected | result | outcome |
|---|---|---|---|
| errors in the decisions | 0 | 0 | PASS |
| errors in the logins | 0 | 0 | PASS |

**Decisions that arrive at random**

| wait | arrivals per second | arrived | errors | mean (ms) | sd | 95% CI (+/-) | median | p95 | blocks | decisions in a block |
|---|---|---|---|---|---|---|---|---|---|---|
| 2s | 0.5 | 23 | 0 | 1734 | 545 | 238 | 2077 | 2092 | 14 | 1.6 |
| 2s | 1 | 62 | 0 | 1478 | 695 | 178 | 1774 | 2105 | 23 | 2.7 |
| 2s | 2 | 145 | 0 | 1409 | 627 | 103 | 1494 | 2129 | 25 | 5.8 |
| 2s | 5 | 314 | 0 | 971 | 603 | 67 | 915 | 2001 | 33 | 9.5 |
| 2s | 10 | 594 | 0 | 587 | 368 | 30 | 533 | 1189 | 60 | 9.9 |
| 2s | 20 | 1173 | 0 | 395 | 201 | 11.6 | 366 | 741 | 118 | 9.9 |
| 500ms | 0.5 | 23 | 0 | 551 | 93 | 41 | 575 | 599 | 20 | 1.1 |
| 500ms | 1 | 62 | 0 | 515 | 132 | 34 | 577 | 598 | 43 | 1.4 |
| 500ms | 2 | 145 | 0 | 471 | 158 | 26 | 574 | 605 | 68 | 2.1 |
| 500ms | 5 | 314 | 0 | 414 | 170 | 19.1 | 454 | 605 | 88 | 3.6 |
| 500ms | 10 | 594 | 0 | 407 | 168 | 13.7 | 425 | 624 | 100 | 5.9 |
| 500ms | 20 | 1173 | 0 | 374 | 152 | 8.8 | 363 | 640 | 127 | 9.2 |

**Logins that arrive at random**

| wait | arrivals per second | arrived | errors | mean (ms) | sd | 95% CI (+/-) | median | p95 | blocks | decisions in a block |
|---|---|---|---|---|---|---|---|---|---|---|
| 2s | 0.5 | 23 | 0 | 2045 | 551 | 240 | 2375 | 2440 | 14 | 1.6 |
| 2s | 1 | 62 | 0 | 1774 | 705 | 180 | 2074 | 2417 | 23 | 2.7 |
| 2s | 2 | 145 | 0 | 1747 | 641 | 106 | 1789 | 2553 | 25 | 5.8 |
| 2s | 4 | 250 | 0 | 1569 | 649 | 81 | 1522 | 2560 | 30 | 8.3 |
| 500ms | 0.5 | 23 | 0 | 847 | 101 | 44 | 872 | 910 | 20 | 1.1 |
| 500ms | 1 | 62 | 0 | 819 | 139 | 35 | 867 | 945 | 43 | 1.4 |
| 500ms | 2 | 145 | 0 | 805 | 194 | 32 | 868 | 1045 | 63 | 2.3 |
| 500ms | 4 | 250 | 0 | 952 | 325 | 41 | 909 | 1682 | 83 | 3.0 |


## T10 - Far machines

Date: 2026-12-28 21:52

**Checks**

| test | expected | result | outcome |
|---|---|---|---|
| nobody is far, logins that ended well | 15 | 15 | PASS |
| the doctor is 50 ms far, the delay is real | yes | yes | PASS |
| the doctor is 50 ms far, logins that ended well | 15 | 15 | PASS |
| the doctor is 100 ms far, the delay is real | yes | yes | PASS |
| the doctor is 100 ms far, logins that ended well | 15 | 15 | PASS |
| the doctor is 200 ms far, the delay is real | yes | yes | PASS |
| the doctor is 200 ms far, logins that ended well | 15 | 15 | PASS |
| the Indy ledger is 50 ms far, the delay is real | yes | yes | PASS |
| the Indy ledger is 50 ms far, logins that ended well | 15 | 15 | PASS |
| the Indy ledger is 100 ms far, the delay is real | yes | yes | PASS |
| the Indy ledger is 100 ms far, logins that ended well | 15 | 15 | PASS |
| the Indy ledger is 200 ms far, the delay is real | yes | yes | PASS |
| the Indy ledger is 200 ms far, logins that ended well | 15 | 15 | PASS |
| the second organization is 50 ms far, the delay is real | yes | yes | PASS |
| the second organization is 50 ms far, logins that ended well | 15 | 15 | PASS |
| the second organization is 100 ms far, the delay is real | yes | yes | PASS |
| the second organization is 100 ms far, logins that ended well | 15 | 15 | PASS |
| the second organization is 200 ms far, the delay is real | yes | yes | PASS |
| the second organization is 200 ms far, logins that ended well | 15 | 15 | PASS |
| everybody is 50 ms far, the delay is real | yes | yes | PASS |
| everybody is 50 ms far, logins that ended well | 15 | 15 | PASS |
| everybody is 100 ms far, the delay is real | yes | yes | PASS |
| everybody is 100 ms far, logins that ended well | 15 | 15 | PASS |
| everybody is 200 ms far, the delay is real | yes | yes | PASS |
| everybody is 200 ms far, logins that ended well | 15 | 15 | PASS |
| Indy nodes that are listening, at the end | 4 | 4 | PASS |

**Mean time of a login (ms), for each distance**

| who is far | round trip (ms) | request | proof | token | message | smartmed | total |
|---|---|---|---|---|---|---|---|
| nobody | 0 | 11 | 204 | 46 | 5 | 2093 | 2359 |
| the doctor | 50 | 9 | 563 | 43 | 5 | 2087 | 2707 |
| the doctor | 100 | 11 | 1009 | 45 | 5 | 2089 | 3159 |
| the doctor | 200 | 10 | 1697 | 41 | 4 | 2084 | 3836 |
| the Indy ledger | 50 | 11 | 726 | 263 | 5 | 2088 | 3093 |
| the Indy ledger | 100 | 10 | 1314 | 483 | 5 | 2086 | 3897 |
| the Indy ledger | 200 | 9 | 4244 | 1248 | 5 | 2085 | 7590 |
| the second organization | 50 | 10 | 192 | 43 | 4 | 2538 | 2786 |
| the second organization | 100 | 10 | 190 | 43 | 4 | 2982 | 3230 |
| the second organization | 200 | 11 | 201 | 43 | 4 | 3883 | 4143 |
| everybody | 50 | 11 | 1142 | 243 | 5 | 2539 | 3940 |
| everybody | 100 | 10 | 3169 | 646 | 5 | 2985 | 6817 |
| everybody | 200 | 11 | 6726 | 1247 | 5 | 3891 | 11879 |

**How many times a login pays the distance**

| who is far | request | proof | token | message | smartmed | total |
|---|---|---|---|---|---|---|
| the doctor | 0.0 | 7.5 | 0.0 | 0.0 | 0.0 | 7.5 |
| the Indy ledger | 0.0 | 20.5 | 6.1 | 0.0 | 0.0 | 26.5 |
| the second organization | 0.0 | 0.0 | 0.0 | 0.0 | 9.0 | 8.9 |
| everybody | 0.0 | 33.6 | 6.2 | 0.0 | 9.0 | 48.8 |


## T11 - A code instead of the email

Date: 2026-12-28 20:41

**Checks**

| test | expected | result | outcome |
|---|---|---|---|
| email: answers of SmartMed | 200 403 | 200 403 | PASS |
| email: same decisions on the blockchain | yes | yes | PASS |
| email: transactions with an email in clear | 10 | 10 | PASS |
| code: answers of SmartMed | 200 403 | 200 403 | PASS |
| code: same decisions on the blockchain | yes | yes | PASS |
| code: transactions with an email in clear | 0 | 0 | PASS |
| with the key, the hospital finds the accesses of the doctor | 5 | 5 | PASS |
| without the key, names found with the list of the doctors | 0 | 0 | PASS |

**Time of one read, with the email and with the code**

| on the blockchain | n | mean (ms) | sd | 95% CI (+/-) | median | p95 |
|---|---|---|---|---|---|---|
| email | 1000 | 1.6 | 0.5 | 0.0 | 1.4 | 2.6 |
| code | 1000 | 1.3 | 0.4 | 0.0 | 1.2 | 2.0 |

**What the blockchain remembers now**

| version | block | who | decision | event |
|---|---|---|---|---|
| email | 4807 | medico@midiacom.uff.br | true | pepAccessPermitted |
| email | 4808 | ospite@example.com | false | pepAccessDenied |
| email | 4809 | medico@midiacom.uff.br | true | pepAccessPermitted |
| email | 4810 | ospite@example.com | false | pepAccessDenied |
| email | 4811 | medico@midiacom.uff.br | true | pepAccessPermitted |
| email | 4812 | ospite@example.com | false | pepAccessDenied |
| email | 4813 | medico@midiacom.uff.br | true | pepAccessPermitted |
| email | 4814 | ospite@example.com | false | pepAccessDenied |
| email | 4815 | medico@midiacom.uff.br | true | pepAccessPermitted |
| email | 4816 | ospite@example.com | false | pepAccessDenied |
| code | 4822 | 381e36c415b5ca41@midiacom.uff.br | true | pepAccessPermitted |
| code | 4823 | 3527ab319b1ea65d@example.com | false | pepAccessDenied |
| code | 4824 | 381e36c415b5ca41@midiacom.uff.br | true | pepAccessPermitted |
| code | 4825 | 3527ab319b1ea65d@example.com | false | pepAccessDenied |
| code | 4826 | 381e36c415b5ca41@midiacom.uff.br | true | pepAccessPermitted |
| code | 4827 | 3527ab319b1ea65d@example.com | false | pepAccessDenied |
| code | 4828 | 381e36c415b5ca41@midiacom.uff.br | true | pepAccessPermitted |
| code | 4829 | 3527ab319b1ea65d@example.com | false | pepAccessDenied |
| code | 4830 | 381e36c415b5ca41@midiacom.uff.br | true | pepAccessPermitted |
| code | 4831 | 3527ab319b1ea65d@example.com | false | pepAccessDenied |

- the code costs -0.3 ms, on a read of 1.6 ms
