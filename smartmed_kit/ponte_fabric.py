#!/usr/bin/env python3
"""
Ponte HTTP -> Hyperledger Fabric per SmartMed.

Il plugin Keycloak (handlers/fabric/ClientApp.java) chiama
    POST http://localhost:9090/verifyEmail     corpo: email=...
e si aspetta come risposta "true" oppure "false".
Nel repository smartmed-mvp questo servizio non c'e': questo file lo sostituisce.

Per ogni richiesta esegue EvaluateRequest sullo smart contract "smartmed"
con il comando "peer chaincode invoke", cioe' con una vera transazione.
Usa solo la libreria standard di Python.
"""
import json
import os
import re
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

SAMPLES = Path(os.environ.get("FABRIC_SAMPLES", Path.home() / "smartmed/fabric-samples"))
ORGS = Path(os.environ.get("FABRIC_ORGS", SAMPLES / "test-network/organizations"))
CANALE = os.environ.get("FABRIC_CHANNEL", "mychannel")
CONTRATTO = os.environ.get("FABRIC_CHAINCODE", "smartmed")
ORDERER = os.environ.get("FABRIC_ORDERER", "localhost:7050")
PEER1 = os.environ.get("FABRIC_PEER1", "localhost:7051")
PEER2 = os.environ.get("FABRIC_PEER2", "localhost:9051")  # vuoto = solo Org1
PORTA = int(os.environ.get("PONTE_PORTA", "9090"))

ORG1 = ORGS / "peerOrganizations/org1.example.com"
ORG2 = ORGS / "peerOrganizations/org2.example.com"
CA_ORDERER = ORGS / "ordererOrganizations/example.com/orderers/orderer.example.com/tls/ca.crt"
CA_PEER1 = ORG1 / "peers/peer0.org1.example.com/tls/ca.crt"
CA_PEER2 = ORG2 / "peers/peer0.org2.example.com/tls/ca.crt"

AMBIENTE = {
    **os.environ,
    "FABRIC_CFG_PATH": str(SAMPLES / "config"),
    "CORE_PEER_TLS_ENABLED": "true",
    "CORE_PEER_LOCALMSPID": "Org1MSP",
    "CORE_PEER_TLS_ROOTCERT_FILE": str(CA_PEER1),
    "CORE_PEER_MSPCONFIGPATH": str(ORG1 / "users/User1@org1.example.com/msp"),
    "CORE_PEER_ADDRESS": PEER1,
}


def valuta(email: str) -> bool:
    """Chiede allo smart contract se l'email e' autorizzata."""
    comando = [
        str(SAMPLES / "bin/peer"), "chaincode", "invoke",
        "-o", ORDERER, "--ordererTLSHostnameOverride", "orderer.example.com",
        "--tls", "--cafile", str(CA_ORDERER),
        "-C", CANALE, "-n", CONTRATTO, "--waitForEvent",
        "--peerAddresses", PEER1, "--tlsRootCertFiles", str(CA_PEER1),
    ]
    if PEER2:
        comando += ["--peerAddresses", PEER2, "--tlsRootCertFiles", str(CA_PEER2)]
    comando += ["-c", json.dumps({"function": "EvaluateRequest", "Args": [email]})]

    esito = subprocess.run(comando, env=AMBIENTE, capture_output=True, text=True, timeout=60)
    testo = esito.stdout + esito.stderr
    risposta = re.search(r'status:200 payload:"(true|false)"', testo)
    if esito.returncode != 0 or not risposta:
        raise RuntimeError(testo.strip()[-600:])
    return risposta.group(1) == "true"


class Ponte(BaseHTTPRequestHandler):
    def rispondi(self, codice: int, testo: str):
        corpo = (testo + "\n").encode()
        self.send_response(codice)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_POST(self):
        if self.path != "/verifyEmail":
            return self.rispondi(404, "non trovato")
        lunghezza = int(self.headers.get("Content-Length", 0))
        campi = parse_qs(self.rfile.read(lunghezza).decode())
        email = campi.get("email", [""])[0]
        try:
            permesso = valuta(email)
        except Exception as errore:  # in caso di errore si nega l'accesso
            print(f"[ponte] ERRORE per {email!r}: {errore}", flush=True)
            return self.rispondi(500, "false")
        print(f"[ponte] {email} -> {permesso}", flush=True)
        self.rispondi(200, str(permesso).lower())

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    for percorso in (SAMPLES / "bin/peer", CA_ORDERER, CA_PEER1):
        if not percorso.exists():
            raise SystemExit(f"Manca {percorso}: la rete Fabric e' avviata?")
    print(f"[ponte] in ascolto su http://localhost:{PORTA}/verifyEmail", flush=True)
    ThreadingHTTPServer.request_queue_size = 128  # quante connessioni possono aspettare (prima 5)
    ThreadingHTTPServer(("127.0.0.1", PORTA), Ponte).serve_forever()
