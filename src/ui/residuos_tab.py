import json
import customtkinter as ctk
from tkinter import ttk

from src.database import listar_residuos_api


class ResiduosTab(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master)
        self._montar_tela()
        self.carregar()

    def _extrair_gre_codigo(self, codigo_ibama, dados_json=None):
        dados_json = dados_json or {}

        for chave in ("greCodigo", "grupoCodigo", "gruCodigo"):
            valor = dados_json.get(chave)
            if valor not in (None, "", 0, "0"):
                try:
                    return int(valor)
                except Exception:
                    pass

        digitos = "".join(filter(str.isdigit, str(codigo_ibama or "")))
        if len(digitos) >= 2:
            return int(digitos[:2])

        return ""

    def _montar_tela(self):
        ctk.CTkLabel(
            self,
            text="Resíduos SINIR",
            font=("Arial", 22, "bold"),
        ).pack(pady=15)

        busca_frame = ctk.CTkFrame(self)
        busca_frame.pack(fill="x", padx=20, pady=10)

        ctk.CTkLabel(busca_frame, text="Pesquisar").pack(side="left", padx=10)
        self.filtro = ctk.CTkEntry(busca_frame, width=350)
        self.filtro.pack(side="left", padx=10)

        ctk.CTkButton(
            busca_frame,
            text="Buscar",
            command=self.carregar,
        ).pack(side="left", padx=6)

        ctk.CTkButton(
            busca_frame,
            text="Limpar",
            command=self.limpar,
        ).pack(side="left", padx=6)

        tabela_frame = ctk.CTkFrame(self)
        tabela_frame.pack(fill="both", expand=True, padx=20, pady=15)

        colunas = ("codigo", "gre", "descricao", "atualizado")
        self.tree = ttk.Treeview(tabela_frame, columns=colunas, show="headings")

        self.tree.heading("codigo", text="Código IBAMA")
        self.tree.heading("gre", text="greCodigo")
        self.tree.heading("descricao", text="Descrição")
        self.tree.heading("atualizado", text="Atualizado em")

        self.tree.column("codigo", width=140)
        self.tree.column("gre", width=90)
        self.tree.column("descricao", width=680)
        self.tree.column("atualizado", width=160)

        self.tree.pack(fill="both", expand=True, padx=10, pady=10)

    def carregar(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        for row in listar_residuos_api(self.filtro.get()):
            dados = {}
            try:
                dados = json.loads(row.get("dados_json") or "{}")
                dados = dados if isinstance(dados, dict) else {}
            except Exception:
                dados = {}

            gre_codigo = self._extrair_gre_codigo(row["codigo_ibama"], dados)

            self.tree.insert(
                "",
                "end",
                values=(
                    row["codigo_ibama"],
                    gre_codigo,
                    row["descricao"],
                    row["atualizado_em"],
                ),
            )

    def limpar(self):
        self.filtro.delete(0, "end")
        self.carregar()
