// A second bridge between Keycloak and Fabric, with the official Fabric Gateway SDK.
// Same address and same answers of ponte_fabric.py, but the connection stays open.
//
//	MODE=read     asks the smart contract, and writes nothing
//	MODE=send     sends the transaction, and answers before it is in a block
//	MODE=write    answers only when the transaction is in a block
//	CODE_KEY=FILE writes a code on the blockchain instead of the email
package main

import (
	"crypto/hmac"
	"crypto/sha256"
	"crypto/x509"
	"encoding/hex"
	"fmt"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"time"

	"github.com/hyperledger/fabric-gateway/pkg/client"
	"github.com/hyperledger/fabric-gateway/pkg/identity"
	"google.golang.org/grpc"
	"google.golang.org/grpc/credentials"
)

var (
	org1     = filepath.Join(os.Getenv("FABRIC_SAMPLES"), "test-network/organizations/peerOrganizations/org1.example.com")
	user     = filepath.Join(org1, "users/User1@org1.example.com/msp")
	mode     = os.Getenv("MODE")
	key      []byte
	contract *client.Contract
)

func must[T any](value T, err error) T {
	if err != nil {
		log.Fatal("[ponte] ERROR: ", err)
	}
	return value
}

func onlyFile(folder string) []byte {
	files := must(filepath.Glob(filepath.Join(folder, "*")))
	if len(files) == 0 {
		log.Fatal("[ponte] ERROR: no file in ", folder)
	}
	return must(os.ReadFile(files[0]))
}

func connect() *client.Gateway {
	authority := must(identity.CertificateFromPEM(must(os.ReadFile(filepath.Join(org1, "peers/peer0.org1.example.com/tls/ca.crt")))))
	pool := x509.NewCertPool()
	pool.AddCert(authority)
	tls := credentials.NewClientTLSFromCert(pool, "peer0.org1.example.com")
	connection := must(grpc.NewClient("dns:///localhost:7051", grpc.WithTransportCredentials(tls)))
	certificate := must(identity.CertificateFromPEM(onlyFile(filepath.Join(user, "signcerts"))))
	private := must(identity.PrivateKeyFromPEM(onlyFile(filepath.Join(user, "keystore"))))
	return must(client.Connect(
		must(identity.NewX509Identity("Org1MSP", certificate)),
		client.WithSign(must(identity.NewPrivateKeySign(private))),
		client.WithClientConnection(connection),
	))
}

func hide(email string) string {
	if len(key) == 0 {
		return email
	}
	email = strings.ToLower(email)
	_, domain, _ := strings.Cut(email, "@")
	code := hmac.New(sha256.New, key)
	code.Write([]byte(email))
	return hex.EncodeToString(code.Sum(nil))[:16] + "@" + domain
}

func ask(who string) ([]byte, error) {
	if mode == "read" {
		return contract.EvaluateTransaction("EvaluateRequest", who)
	}
	answer, commit, err := contract.SubmitAsync("EvaluateRequest", client.WithArguments(who))
	if err != nil {
		return nil, err
	}
	if mode == "send" {
		go written(who, commit)
		return answer, nil
	}
	return answer, written(who, commit)
}

func written(who string, commit *client.Commit) error {
	status, err := commit.Status()
	if err == nil && !status.Successful {
		err = fmt.Errorf("transaction not valid: %v", status.Code)
	}
	if err != nil {
		log.Printf("[ponte] ERROR: %s is not on the blockchain: %v", who, err)
	}
	return err
}

func verify(response http.ResponseWriter, request *http.Request) {
	who := hide(request.PostFormValue("email"))
	start := time.Now()
	answer, err := ask(who)
	took := float64(time.Since(start).Microseconds()) / 1000
	response.Header().Set("Fabric-Milliseconds", fmt.Sprintf("%.3f", took))
	if err != nil {
		log.Printf("[ponte] ERROR for %s: %v", who, err)
		http.Error(response, "false", http.StatusInternalServerError)
		return
	}
	log.Printf("[ponte] %s -> %s (%s, %.1f ms)", who, answer, mode, took)
	fmt.Fprintln(response, string(answer))
}

func main() {
	log.SetFlags(0)
	if mode != "read" && mode != "send" && mode != "write" {
		log.Fatal("[ponte] ERROR: MODE must be read, send or write")
	}
	if file := os.Getenv("CODE_KEY"); file != "" {
		key = must(os.ReadFile(file))
	}
	gateway := connect()
	defer gateway.Close()
	contract = gateway.GetNetwork("mychannel").GetContract("smartmed")
	http.HandleFunc("POST /verifyEmail", verify)
	log.Printf("[ponte] SDK bridge on http://localhost:9090/verifyEmail, mode %s, code %t", mode, len(key) > 0)
	log.Fatal(http.ListenAndServe("127.0.0.1:9090", nil))
}
