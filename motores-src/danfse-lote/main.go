// danfse-lote: gera DANFSe em PDF a partir de XMLs de NFS-e, sem servidor HTTP.
// Usa o mesmo código da Receita Federal (calculadora-rtc-gerador-danfse); o build copia
// este arquivo para cmd/danfse-lote dentro daquele módulo.
//
// Entrada (stdin, JSON):  {"stc":0,"canhoto":true,"itens":[{"xml":"a.xml","pdf":"a.pdf"}]}
// Saída (stdout, 1 JSON por linha): {"i":0,"ok":true,"bytes":12345} ou {"i":0,"ok":false,"erro":"..."}
package main

import (
	"bufio"
	"context"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"

	pdfapp "danfse-service/internal/app"
	"danfse-service/internal/domain/enums"
	"danfse-service/internal/domain/localidade"
	"danfse-service/internal/renderer"
	"danfse-service/internal/service"
)

type item struct {
	XML string `json:"xml"`
	PDF string `json:"pdf"`
}

type pedido struct {
	STC     int    `json:"stc"`
	Canhoto *bool  `json:"canhoto"`
	Itens   []item `json:"itens"`
}

type resultado struct {
	I     int    `json:"i"`
	OK    bool   `json:"ok"`
	Bytes int    `json:"bytes,omitempty"`
	Erro  string `json:"erro,omitempty"`
}

func main() {
	out := bufio.NewWriter(os.Stdout)
	defer out.Flush()
	enc := json.NewEncoder(out)

	if len(os.Args) > 1 && os.Args[1] == "--versao" {
		fmt.Fprintln(out, "danfse-lote 1")
		return
	}

	var p pedido
	if err := json.NewDecoder(os.Stdin).Decode(&p); err != nil {
		enc.Encode(resultado{I: -1, Erro: "pedido inválido: " + err.Error()})
		os.Exit(2)
	}
	situacao, ok := enums.SituacaoNotaPorSTC(p.STC)
	if !ok {
		enc.Encode(resultado{I: -1, Erro: "situação inválida (use 0, 1 ou 2)"})
		os.Exit(2)
	}
	canhoto := true
	if p.Canhoto != nil {
		canhoto = *p.Canhoto
	}

	rend, err := renderer.NewRenderer()
	if err != nil {
		enc.Encode(resultado{I: -1, Erro: "renderizador: " + err.Error()})
		os.Exit(1)
	}
	svc := pdfapp.NewPdfServiceWithDependencies(localidade.BuscarMunicipioGerado, rend, service.NovoServicoApresentacaoDanfse())

	for i, it := range p.Itens {
		r := resultado{I: i}
		dados, err := os.ReadFile(it.XML)
		if err == nil && len(dados) > service.MaxXMLInputSize {
			err = fmt.Errorf("XML maior que %d bytes", service.MaxXMLInputSize)
		}
		var pdf []byte
		if err == nil {
			pdf, err = svc.Executar(context.Background(), dados, situacao, canhoto)
		}
		if err == nil {
			_ = os.MkdirAll(filepath.Dir(it.PDF), 0o755)
			err = os.WriteFile(it.PDF, pdf, 0o644)
		}
		if err != nil {
			r.Erro = err.Error()
		} else {
			r.OK, r.Bytes = true, len(pdf)
		}
		enc.Encode(r)
		out.Flush()
	}
}
