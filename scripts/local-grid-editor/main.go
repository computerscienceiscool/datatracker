// Local Datatracker helper built against the pinned, unmodified Ex3.5 service.
package main

import (
	"context"
	"flag"
	"log"
	"net/http"
	"os"
	"strings"
	"time"

	"github.com/computerscienceiscool/grid-examples/ex3.5-grid-editor-dtls/service"
)

func main() {
	listen := flag.String("listen", "0.0.0.0:3000", "container HTTP listener; publish only to host loopback")
	root := flag.String("data-root", "", "private local editor state directory")
	credentialFile := flag.String("credential-file", "", "server-only bootstrap credential file")
	initializerScript := flag.String("initializer-script", "", "existing Node document initializer script")
	flag.Parse()
	if *root == "" || *credentialFile == "" || *initializerScript == "" {
		log.Fatal("data-root, credential-file, and initializer-script are required")
	}
	// Read the credential from a private file so it never enters command arguments.
	credential, err := os.ReadFile(*credentialFile)
	if err != nil || len(strings.TrimSpace(string(credential))) == 0 {
		log.Fatal("local editor credential file is unavailable or empty")
	}
	app, err := service.NewApp(*root, service.AppOptions{
		RemoteAccessToken:   strings.TrimSpace(string(credential)),
		DocumentInitializer: service.NewNodeDocumentInitializer("node", *initializerScript),
	})
	if err != nil {
		log.Fatal("cannot initialize local editor state")
	}
	server, err := service.NewServerWithEmbedding(app, "websocket", []string{
		"http://127.0.0.1:8000", "http://localhost:8000",
	})
	if err != nil {
		log.Fatal("cannot initialize local editor HTTP service")
	}
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	if _, err := app.StartDTLSPeerDelivery(ctx, service.DTLSPeerConfig{ListenEndpoint: "127.0.0.1:0"}); err != nil {
		log.Fatal("cannot initialize local editor peer transport")
	}
	log.Printf("local Datatracker editor listening on %s", *listen)
	httpServer := &http.Server{Addr: *listen, Handler: server.Handler(), ReadHeaderTimeout: 5 * time.Second}
	if err := httpServer.ListenAndServe(); err != nil {
		log.Fatal("local editor HTTP service stopped")
	}
}
