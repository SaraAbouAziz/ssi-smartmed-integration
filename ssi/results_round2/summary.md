# Results of the tests

## Test environment

Date: 2026-12-28 19:25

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


## T1 - Faults

Date: 2026-12-28 19:47

**Checks**

| test | expected | result | outcome |
|---|---|---|---|
| no token | 401 | 401 | PASS |
| token older than 300 seconds | 401 | 401 | PASS |
| one Indy node of 4 off, new login | 200 | 200 | PASS |
| one Indy node of 4 off, token already given | 200 | 200 | PASS |
| all the Indy nodes off, new login | denied | denied | PASS |
| all the Indy nodes off, token already given | 200 | 200 | PASS |
| revocation service off, new login | denied | denied | PASS |
| revocation service off, token already given | 200 | 200 | PASS |
| Verifier agent off, new login | denied | denied | PASS |
| Verifier agent off, token already given | 200 | 200 | PASS |
| Fabric peer of Org2 off, new login | denied | denied | PASS |
| Fabric peer of Org2 off, token already given | denied | denied | PASS |
| Fabric orderer off, new login | denied | denied | PASS |
| Fabric orderer off, token already given | denied | denied | PASS |
| bridge off, new login | denied | denied | PASS |
| bridge off, token already given | denied | denied | PASS |
| Keycloak off, new login | denied | denied | PASS |
| Keycloak off, token already given | denied | denied | PASS |

**One part switched off at a time**

| switched off | new login | answer after (s) | token already given | answer after (s) | works again after (s) |
|---|---|---|---|---|---|
| one Indy node of 4 | 200 | 2.3 | 200 | 2.1 | 3 |
| all the Indy nodes | no token | 30.0 | 200 | 2.1 | 8 |
| revocation service | no token | 0.2 | 200 | 2.1 | 3 |
| Verifier agent | no token | 0.0 | 200 | 2.1 | 5 |
| Fabric peer of Org2 | 403 | 0.3 | 403 | 0.1 | 3 |
| Fabric orderer | 403 | 0.3 | 403 | 0.1 | 8 |
| bridge | 403 | 0.3 | 403 | 0.0 | 7 |
| Keycloak | no token | 0.2 | 500 | 0.0 | 12 |


## T2 - Latency

Date: 2026-12-28 19:32

**Checks**

| test | expected | result | outcome |
|---|---|---|---|
| logins that ended well | 50 | 50 | PASS |

**One complete login**

| step | n | mean (ms) | sd | 95% CI (+/-) | median | p95 |
|---|---|---|---|---|---|---|
| request | 50 | 10.7 | 1.8 | 0.5 | 10.7 | 13.5 |
| proof | 50 | 192 | 21 | 6.1 | 187 | 237 |
| token | 50 | 48 | 8.3 | 2.4 | 48 | 60 |
| message | 50 | 5.2 | 1.3 | 0.4 | 4.9 | 8.5 |
| smartmed | 50 | 2094 | 9.9 | 2.8 | 2092 | 2110 |
| total | 50 | 2350 | 31 | 8.9 | 2347 | 2414 |

**Single parts**

| part | n | mean (ms) | sd | 95% CI (+/-) | median | p95 |
|---|---|---|---|---|---|---|
| proof, license that cannot be revoked | 50 | 105 | 12.6 | 3.6 | 102 | 124 |
| proof, license checked for revocation | 50 | 210 | 26 | 7.4 | 207 | 259 |
| token with a password (before the SSI) | 50 | 25 | 2.3 | 0.6 | 24 | 30 |
| smart contract, only read (query) | 50 | 53 | 4.3 | 1.2 | 52 | 61 |
| smart contract, written in a block (bridge) | 50 | 2074 | 8.0 | 2.3 | 2073 | 2088 |

- the SSI part (all but SmartMed) is 11% of a login

## T3 - Load

Date: 2026-12-28 19:45

**Checks**

| test | expected | result | outcome |
|---|---|---|---|
| errors in the logins | 0 | 0 | PASS |
| errors in the decisions | 0 | 0 | PASS |

**Complete logins, each doctor with his Holder**

| at the same time | requests | errors | per second | mean (ms) | median | p95 | CPU | proof (ms) | token (ms) | SmartMed (ms) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 25 | 0 | 0.42 | 2369 | 2364 | 2398 | 12% | 220 | 45 | 2090 |
| 2 | 50 | 0 | 0.83 | 2404 | 2399 | 2427 | 16% | 236 | 52 | 2095 |
| 5 | 115 | 0 | 1.92 | 2679 | 2676 | 2741 | 26% | 408 | 94 | 2128 |
| 10 | 440 | 0 | 7.33 | 1359 | 1351 | 1458 | 78% | 749 | 187 | 313 |
| 20 | 440 | 0 | 7.33 | 2760 | 2757 | 3011 | 81% | 1429 | 444 | 543 |

**Only the decision, with a token already given**

| at the same time | requests | errors | per second | mean (ms) | median | p95 | CPU |
|---|---|---|---|---|---|---|---|
| 1 | 29 | 0 | 0.48 | 2086 | 2085 | 2102 | 11% |
| 2 | 58 | 0 | 0.97 | 2091 | 2089 | 2108 | 11% |
| 5 | 140 | 0 | 2.33 | 2133 | 2133 | 2160 | 14% |
| 10 | 1980 | 0 | 33.00 | 302 | 301 | 333 | 85% |
| 20 | 2151 | 0 | 35.85 | 557 | 556 | 651 | 97% |

**Who uses the processor (%)**

| doctors | wallets of the doctors | Verifier | Indy ledger | Fabric | Keycloak | SmartMed |
|---|---|---|---|---|---|---|
| 1 | 1 | 1 | 7 | 1 | 1 | 1 |
| 2 | 2 | 2 | 8 | 1 | 1 | 1 |
| 5 | 4 | 5 | 9 | 1 | 1 | 3 |
| 10 | 16 | 22 | 15 | 3 | 5 | 12 |
| 20 | 18 | 22 | 17 | 3 | 4 | 13 |

- 20 apps: 2 connections found a full queue and had to try again

## T4 - Traceability

Date: 2026-12-28 19:28

**Checks**

| test | expected | result | outcome |
|---|---|---|---|
| transactions written | 10 | 10 | PASS |
| blockchain and SmartMed say the same | yes | yes | PASS |
| all valid and signed by two organizations | yes | yes | PASS |
| Org1 and Org2 have the same chain | yes | yes | PASS |
| personal data on the Indy ledger | 0 | 0 | PASS |

**What the blockchain remembers**

| block | email | decision | event | signatures | state |
|---|---|---|---|---|---|
| 1320 | medico@midiacom.uff.br | true | pepAccessPermitted | 2 | VALID |
| 1321 | ospite@example.com | false | pepAccessDenied | 2 | VALID |
| 1322 | medico@midiacom.uff.br | true | pepAccessPermitted | 2 | VALID |
| 1323 | ospite@example.com | false | pepAccessDenied | 2 | VALID |
| 1324 | medico@midiacom.uff.br | true | pepAccessPermitted | 2 | VALID |
| 1325 | ospite@example.com | false | pepAccessDenied | 2 | VALID |
| 1326 | medico@midiacom.uff.br | true | pepAccessPermitted | 2 | VALID |
| 1327 | ospite@example.com | false | pepAccessDenied | 2 | VALID |
| 1328 | medico@midiacom.uff.br | true | pepAccessPermitted | 2 | VALID |
| 1329 | ospite@example.com | false | pepAccessDenied | 2 | VALID |

- transactions read on the Indy ledger: 48
- Fabric transactions with the email in clear: 10 of 10
- blocks 1320-1329 of mychannel are in blocks.csv

## T5 - Revocation

Date: 2026-12-28 19:27

**Checks**

| test | expected | result | outcome |
|---|---|---|---|
| license without a Keycloak user | no token | no token | PASS |
| license and Keycloak user | 200 | 200 | PASS |
| disabled Keycloak user | no token | no token | PASS |
| revoked license | no token | no token | PASS |
| proof made before the revocation | no token | no token | PASS |
| revocation not asked | no token | no token | PASS |
| old list of the revocations | no token | no token | PASS |
| new license after the revocation | 200 | 200 | PASS |
| refused right after a revocation | 10 of 10 | 10 of 10 | PASS |

**Times of the revocation**

| step | n | mean (ms) | sd | 95% CI (+/-) | median | p95 |
|---|---|---|---|---|---|---|
| issue a license | 10 | 182 | 2.3 | 1.6 | 182 | 186 |
| revoke and publish on the ledger | 10 | 2348 | 794 | 568 | 2600 | 2639 |
| login refused after the revocation | 10 | 219 | 18.6 | 13.3 | 220 | 252 |

- revocation not asked: the Verifier says verified = true
- old list of the revocations: the Verifier says verified = true
- token given before the revocation, used after it: 200

## T6 - Security

Date: 2026-12-28 19:27

**Checks**

| test | expected | result | outcome |
|---|---|---|---|
| medico@midiacom.uff.br | 200 | 200 | PASS |
| nessuno@midiacom.uff.br | no token | no token | PASS |
| ospite@example.com | 403 | 403 | PASS |
| only the secret | 403 | 403 | PASS |
| token of another user | no token | no token | PASS |
| list of the users | 403 | 403 | PASS |
| password of the doctor | no token | no token | PASS |
| invented proof | no token | no token | PASS |
| proof used twice | no token | no token | PASS |
| false license | no token | no token | PASS |
| old proof | no token | no token | PASS |
| password in the browser | no token | no token | PASS |
| password with another client | 403 | 403 | PASS |
| token without a new proof | no token | no token | PASS |
| changed token | 401 | 401 | PASS |
| tokens given by one proof | 1 1 1 1 1 | 1 1 1 1 1 | PASS |
| services visible from outside | none | none | PASS |

- before closing the browser login, the stolen password gave: 200
- before closing the refresh tokens, a second token without a proof: GOT A TOKEN
