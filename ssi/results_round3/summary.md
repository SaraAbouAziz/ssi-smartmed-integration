# Results of the tests

## Test environment

Date: 2026-12-28 19:48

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

Date: 2026-12-28 20:10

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
| one Indy node of 4 | 200 | 2.4 | 200 | 2.1 | 3 |
| all the Indy nodes | no token | 30.0 | 200 | 2.1 | 8 |
| revocation service | no token | 0.2 | 200 | 2.1 | 3 |
| Verifier agent | no token | 0.0 | 200 | 2.1 | 5 |
| Fabric peer of Org2 | 403 | 0.3 | 403 | 0.1 | 3 |
| Fabric orderer | 403 | 0.3 | 403 | 0.1 | 10 |
| bridge | 403 | 0.3 | 403 | 0.0 | 7 |
| Keycloak | no token | 0.2 | 500 | 0.0 | 12 |


## T2 - Latency

Date: 2026-12-28 19:55

**Checks**

| test | expected | result | outcome |
|---|---|---|---|
| logins that ended well | 50 | 50 | PASS |

**One complete login**

| step | n | mean (ms) | sd | 95% CI (+/-) | median | p95 |
|---|---|---|---|---|---|---|
| request | 50 | 10.3 | 1.5 | 0.4 | 10.2 | 12.8 |
| proof | 50 | 189 | 19.3 | 5.5 | 186 | 223 |
| token | 50 | 48 | 7.9 | 2.3 | 47 | 61 |
| message | 50 | 5.3 | 1.1 | 0.3 | 5.2 | 7.2 |
| smartmed | 50 | 2094 | 8.9 | 2.5 | 2092 | 2111 |
| total | 50 | 2347 | 27 | 7.7 | 2343 | 2387 |

**Single parts**

| part | n | mean (ms) | sd | 95% CI (+/-) | median | p95 |
|---|---|---|---|---|---|---|
| proof, license that cannot be revoked | 50 | 103 | 9.3 | 2.6 | 102 | 114 |
| proof, license checked for revocation | 50 | 197 | 20 | 5.7 | 193 | 233 |
| token with a password (before the SSI) | 50 | 22 | 1.7 | 0.5 | 22 | 25 |
| smart contract, only read (query) | 50 | 50 | 9.5 | 2.7 | 48 | 55 |
| smart contract, written in a block (bridge) | 50 | 2069 | 5.7 | 1.6 | 2068 | 2077 |

- the SSI part (all but SmartMed) is 11% of a login

## T3 - Load

Date: 2026-12-28 20:08

**Checks**

| test | expected | result | outcome |
|---|---|---|---|
| errors in the logins | 0 | 0 | PASS |
| errors in the decisions | 0 | 0 | PASS |

**Complete logins, each doctor with his Holder**

| at the same time | requests | errors | per second | mean (ms) | median | p95 | CPU | proof (ms) | token (ms) | SmartMed (ms) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 25 | 0 | 0.42 | 2361 | 2358 | 2374 | 12% | 220 | 40 | 2086 |
| 2 | 50 | 0 | 0.83 | 2398 | 2397 | 2429 | 17% | 232 | 51 | 2094 |
| 5 | 110 | 0 | 1.83 | 2710 | 2704 | 2792 | 27% | 441 | 99 | 2120 |
| 10 | 440 | 0 | 7.33 | 1359 | 1343 | 1469 | 77% | 752 | 187 | 310 |
| 20 | 440 | 0 | 7.33 | 2696 | 2690 | 2845 | 80% | 1442 | 409 | 546 |

**Only the decision, with a token already given**

| at the same time | requests | errors | per second | mean (ms) | median | p95 | CPU |
|---|---|---|---|---|---|---|---|
| 1 | 29 | 0 | 0.48 | 2081 | 2080 | 2093 | 9% |
| 2 | 58 | 0 | 0.97 | 2090 | 2089 | 2107 | 10% |
| 5 | 140 | 0 | 2.33 | 2131 | 2131 | 2147 | 14% |
| 10 | 2060 | 0 | 34.33 | 291 | 291 | 319 | 86% |
| 20 | 2232 | 0 | 37.20 | 538 | 537 | 626 | 97% |

**Who uses the processor (%)**

| doctors | wallets of the doctors | Verifier | Indy ledger | Fabric | Keycloak | SmartMed |
|---|---|---|---|---|---|---|
| 1 | 1 | 1 | 8 | 1 | 1 | 1 |
| 2 | 2 | 2 | 9 | 1 | 1 | 1 |
| 5 | 4 | 5 | 10 | 1 | 2 | 3 |
| 10 | 16 | 22 | 15 | 3 | 5 | 12 |
| 20 | 17 | 22 | 16 | 3 | 4 | 13 |


## T4 - Traceability

Date: 2026-12-28 19:51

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
| 2265 | medico@midiacom.uff.br | true | pepAccessPermitted | 2 | VALID |
| 2266 | ospite@example.com | false | pepAccessDenied | 2 | VALID |
| 2267 | medico@midiacom.uff.br | true | pepAccessPermitted | 2 | VALID |
| 2268 | ospite@example.com | false | pepAccessDenied | 2 | VALID |
| 2269 | medico@midiacom.uff.br | true | pepAccessPermitted | 2 | VALID |
| 2270 | ospite@example.com | false | pepAccessDenied | 2 | VALID |
| 2271 | medico@midiacom.uff.br | true | pepAccessPermitted | 2 | VALID |
| 2272 | ospite@example.com | false | pepAccessDenied | 2 | VALID |
| 2273 | medico@midiacom.uff.br | true | pepAccessPermitted | 2 | VALID |
| 2274 | ospite@example.com | false | pepAccessDenied | 2 | VALID |

- transactions read on the Indy ledger: 59
- Fabric transactions with the email in clear: 10 of 10
- blocks 2265-2274 of mychannel are in blocks.csv

## T5 - Revocation

Date: 2026-12-28 19:50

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
| issue a license | 10 | 193 | 19.9 | 14.2 | 184 | 244 |
| revoke and publish on the ledger | 10 | 2338 | 784 | 561 | 2580 | 2630 |
| login refused after the revocation | 10 | 223 | 18.5 | 13.2 | 226 | 250 |

- revocation not asked: the Verifier says verified = true
- old list of the revocations: the Verifier says verified = true
- token given before the revocation, used after it: 200

## T6 - Security

Date: 2026-12-28 19:50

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
