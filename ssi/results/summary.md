# Results of the tests

## Test environment

Date: 2026-12-28 14:35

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

Date: 2026-12-28 14:50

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
| Keycloak | no token | 0.2 | 500 | 0.0 | 12 |


## T2 - Latency

Date: 2026-12-28 14:41

**Checks**

| test | expected | result | outcome |
|---|---|---|---|
| logins that ended well | 50 | 50 | PASS |

**One complete login**

| step | n | mean (ms) | sd | 95% CI (+/-) | median | p95 |
|---|---|---|---|---|---|---|
| request | 50 | 9 | 1 | 0 | 9 | 12 |
| proof | 50 | 182 | 20 | 6 | 179 | 224 |
| token | 50 | 43 | 7 | 2 | 42 | 58 |
| message | 50 | 5 | 1 | 0 | 4 | 8 |
| smartmed | 50 | 2090 | 8 | 2 | 2090 | 2104 |
| total | 50 | 2329 | 28 | 8 | 2320 | 2381 |

**Single parts**

| part | n | mean (ms) | sd | 95% CI (+/-) | median | p95 |
|---|---|---|---|---|---|---|
| proof, license that cannot be revoked | 50 | 95 | 7 | 2 | 94 | 101 |
| proof, license checked for revocation | 50 | 182 | 18 | 5 | 181 | 215 |
| token with a password (before the SSI) | 50 | 21 | 2 | 0 | 21 | 23 |
| smart contract, only read (query) | 50 | 45 | 2 | 1 | 45 | 50 |
| smart contract, written in a block (bridge) | 50 | 2070 | 8 | 2 | 2070 | 2082 |

- the SSI part (all but SmartMed) is 10% of a login

## T3 - Load

Date: 2026-12-28 14:47

**Checks**

| test | expected | result | outcome |
|---|---|---|---|
| errors in the logins | 0 | 0 | PASS |
| errors in the decisions | 0 | 0 | PASS |

**Complete logins, each doctor with his Holder**

| at the same time | requests | errors | per second | mean (ms) | median | p95 | CPU | proof (ms) | token (ms) | SmartMed (ms) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 40 | 0 | 0.42 | 2361 | 2359 | 2392 | 12% | 220 | 40 | 2087 |
| 2 | 40 | 0 | 0.84 | 2391 | 2392 | 2415 | 15% | 230 | 52 | 2089 |
| 5 | 40 | 0 | 1.89 | 2639 | 2639 | 2682 | 24% | 395 | 86 | 2111 |
| 10 | 40 | 0 | 7.38 | 1353 | 1335 | 1456 | 77% | 739 | 182 | 328 |

**Only the decision, with a token already given**

| at the same time | requests | errors | per second | mean (ms) | median | p95 | CPU |
|---|---|---|---|---|---|---|---|
| 1 | 40 | 0 | 0.48 | 2085 | 2083 | 2103 | 9% |
| 2 | 40 | 0 | 0.95 | 2097 | 2097 | 2111 | 11% |
| 5 | 40 | 0 | 2.35 | 2128 | 2130 | 2144 | 12% |
| 10 | 40 | 0 | 32.87 | 302 | 300 | 327 | 88% |
| 20 | 40 | 0 | 7.97 | 946 | 507 | 2884 | 26% |


## T4 - Traceability

Date: 2026-12-28 14:37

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
| 60 | medico@midiacom.uff.br | true | pepAccessPermitted | 2 | VALID |
| 61 | ospite@example.com | false | pepAccessDenied | 2 | VALID |
| 62 | medico@midiacom.uff.br | true | pepAccessPermitted | 2 | VALID |
| 63 | ospite@example.com | false | pepAccessDenied | 2 | VALID |
| 64 | medico@midiacom.uff.br | true | pepAccessPermitted | 2 | VALID |
| 65 | ospite@example.com | false | pepAccessDenied | 2 | VALID |
| 66 | medico@midiacom.uff.br | true | pepAccessPermitted | 2 | VALID |
| 67 | ospite@example.com | false | pepAccessDenied | 2 | VALID |
| 68 | medico@midiacom.uff.br | true | pepAccessPermitted | 2 | VALID |
| 69 | ospite@example.com | false | pepAccessDenied | 2 | VALID |

- transactions read on the Indy ledger: 26
- Fabric transactions with the email in clear: 10 of 10
- blocks 60-69 of mychannel are in blocks.csv

## T5 - Revocation

Date: 2026-12-28 14:37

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
| issue a license | 10 | 182 | 4 | 2 | 180 | 188 |
| revoke and publish on the ledger | 10 | 2358 | 793 | 492 | 2606 | 2621 |
| login refused after the revocation | 10 | 205 | 8 | 5 | 204 | 217 |

- revocation not asked: the Verifier says verified = true
- old list of the revocations: the Verifier says verified = true
- token given before the revocation, used after it: 200

## T6 - Security

Date: 2026-12-28 14:36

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
