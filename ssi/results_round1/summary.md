# Results of the tests

## Test environment

Date: 2026-12-28 19:02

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

Date: 2026-12-28 19:25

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
| Fabric orderer | 403 | 0.3 | 403 | 0.1 | 8 |
| bridge | 403 | 0.3 | 403 | 0.0 | 7 |
| Keycloak | no token | 0.2 | 500 | 0.0 | 14 |


## T2 - Latency

Date: 2026-12-28 19:09

**Checks**

| test | expected | result | outcome |
|---|---|---|---|
| logins that ended well | 50 | 50 | PASS |

**One complete login**

| step | n | mean (ms) | sd | 95% CI (+/-) | median | p95 |
|---|---|---|---|---|---|---|
| request | 50 | 11.6 | 2.2 | 0.6 | 11.3 | 16.5 |
| proof | 50 | 203 | 25 | 7.0 | 200 | 244 |
| token | 50 | 52 | 7.6 | 2.2 | 51 | 67 |
| message | 50 | 5.8 | 1.5 | 0.4 | 5.3 | 9.1 |
| smartmed | 50 | 2107 | 10.5 | 3.0 | 2107 | 2121 |
| total | 50 | 2379 | 31 | 8.7 | 2375 | 2438 |

**Single parts**

| part | n | mean (ms) | sd | 95% CI (+/-) | median | p95 |
|---|---|---|---|---|---|---|
| proof, license that cannot be revoked | 50 | 125 | 17.6 | 5.0 | 127 | 151 |
| proof, license checked for revocation | 50 | 223 | 27 | 7.6 | 217 | 272 |
| token with a password (before the SSI) | 50 | 22 | 1.7 | 0.5 | 23 | 25 |
| smart contract, only read (query) | 50 | 53 | 3.7 | 1.1 | 52 | 59 |
| smart contract, written in a block (bridge) | 50 | 2083 | 11.0 | 3.1 | 2083 | 2102 |

- the SSI part (all but SmartMed) is 11% of a login

## T3 - Load

Date: 2026-12-28 19:22

**Checks**

| test | expected | result | outcome |
|---|---|---|---|
| errors in the logins | 0 | 0 | PASS |
| errors in the decisions | 0 | 0 | PASS |

**Complete logins, each doctor with his Holder**

| at the same time | requests | errors | per second | mean (ms) | median | p95 | CPU | proof (ms) | token (ms) | SmartMed (ms) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 25 | 0 | 0.42 | 2384 | 2382 | 2402 | 13% | 225 | 44 | 2098 |
| 2 | 48 | 0 | 0.80 | 2412 | 2411 | 2440 | 16% | 232 | 55 | 2102 |
| 5 | 110 | 0 | 1.83 | 2712 | 2706 | 2803 | 27% | 422 | 103 | 2132 |
| 10 | 450 | 0 | 7.50 | 1356 | 1345 | 1519 | 77% | 742 | 188 | 317 |
| 20 | 460 | 0 | 7.67 | 2634 | 2628 | 2831 | 82% | 1361 | 426 | 507 |

**Only the decision, with a token already given**

| at the same time | requests | errors | per second | mean (ms) | median | p95 | CPU |
|---|---|---|---|---|---|---|---|
| 1 | 29 | 0 | 0.48 | 2080 | 2079 | 2095 | 9% |
| 2 | 58 | 0 | 0.97 | 2095 | 2095 | 2121 | 12% |
| 5 | 140 | 0 | 2.33 | 2137 | 2137 | 2161 | 14% |
| 10 | 1932 | 0 | 32.20 | 311 | 307 | 355 | 84% |
| 20 | 2192 | 0 | 36.53 | 546 | 546 | 648 | 96% |

**Who uses the processor (%)**

| doctors | wallets of the doctors | Verifier | Indy ledger | Fabric | Keycloak | SmartMed |
|---|---|---|---|---|---|---|
| 1 | 1 | 1 | 8 | 1 | 0 | 1 |
| 2 | 2 | 2 | 8 | 1 | 1 | 2 |
| 5 | 4 | 5 | 10 | 1 | 2 | 3 |
| 10 | 16 | 21 | 15 | 3 | 5 | 12 |
| 20 | 18 | 23 | 16 | 3 | 4 | 13 |

- 20 apps: 2 connections found a full queue and had to try again

## T4 - Traceability

Date: 2026-12-28 19:05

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
| 378 | medico@midiacom.uff.br | true | pepAccessPermitted | 2 | VALID |
| 379 | ospite@example.com | false | pepAccessDenied | 2 | VALID |
| 380 | medico@midiacom.uff.br | true | pepAccessPermitted | 2 | VALID |
| 381 | ospite@example.com | false | pepAccessDenied | 2 | VALID |
| 382 | medico@midiacom.uff.br | true | pepAccessPermitted | 2 | VALID |
| 383 | ospite@example.com | false | pepAccessDenied | 2 | VALID |
| 384 | medico@midiacom.uff.br | true | pepAccessPermitted | 2 | VALID |
| 385 | ospite@example.com | false | pepAccessDenied | 2 | VALID |
| 386 | medico@midiacom.uff.br | true | pepAccessPermitted | 2 | VALID |
| 387 | ospite@example.com | false | pepAccessDenied | 2 | VALID |

- transactions read on the Indy ledger: 37
- Fabric transactions with the email in clear: 10 of 10
- blocks 378-387 of mychannel are in blocks.csv

## T5 - Revocation

Date: 2026-12-28 19:04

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
| issue a license | 10 | 195 | 18.3 | 13.1 | 190 | 245 |
| revoke and publish on the ledger | 10 | 2312 | 780 | 558 | 2562 | 2591 |
| login refused after the revocation | 10 | 241 | 24 | 17.1 | 236 | 278 |

- revocation not asked: the Verifier says verified = true
- old list of the revocations: the Verifier says verified = true
- token given before the revocation, used after it: 200

## T6 - Security

Date: 2026-12-28 19:04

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
