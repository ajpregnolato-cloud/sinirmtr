import customtkinter as ctk
from tkinter import ttk, messagebox, filedialog

from src.empresa_importer import importar_empresas, EmpresaImporterError

from src.database import (
    salvar_empresa_sinir,
    listar_empresas_sinir,
    desativar_empresa_sinir,
)


class CadastrosTab(ctk.CTkFrame):
    def __init__(self, master, log_callback=None):
        super().__init__(master)
        self.log_callback = log_callback or (lambda msg: None)
        self._montar_tela()
        self.carregar_empresas()

    def _montar_tela(self):
        ctk.CTkLabel(
            self,
            text="Cadastros - Empresas SINIR",
            font=("Arial", 20, "bold"),
        ).pack(pady=15)

        form = ctk.CTkFrame(self)
        form.pack(fill="x", padx=20, pady=10)

        self.cnpj = self._campo(form, "CNPJ", 0)
        self.codigo = self._campo(form, "Código Unidade SINIR", 1)
        self.razao = self._campo(form, "Razão Social", 2)
        self.fantasia = self._campo(form, "Nome Fantasia", 3)

        papeis_frame = ctk.CTkFrame(form)
        papeis_frame.grid(row=4, column=0, columnspan=2, padx=10, pady=10, sticky="w")

        ctk.CTkLabel(papeis_frame, text="Papéis da empresa").pack(anchor="w", padx=10, pady=(8, 4))

        self.var_gerador = ctk.BooleanVar(value=False)
        self.var_transportador = ctk.BooleanVar(value=False)
        self.var_destinador = ctk.BooleanVar(value=False)
        self.var_armazenador = ctk.BooleanVar(value=False)

        ctk.CTkCheckBox(papeis_frame, text="Gerador", variable=self.var_gerador).pack(side="left", padx=10, pady=8)
        ctk.CTkCheckBox(papeis_frame, text="Transportador", variable=self.var_transportador).pack(side="left", padx=10, pady=8)
        ctk.CTkCheckBox(papeis_frame, text="Destinador", variable=self.var_destinador).pack(side="left", padx=10, pady=8)
        ctk.CTkCheckBox(papeis_frame, text="Armazenador Temporário", variable=self.var_armazenador).pack(side="left", padx=10, pady=8)

        botoes = ctk.CTkFrame(self)
        botoes.pack(fill="x", padx=20, pady=5)

        ctk.CTkButton(botoes, text="Salvar", command=self.salvar).pack(side="left", padx=6)
        ctk.CTkButton(botoes, text="Limpar", command=self.limpar).pack(side="left", padx=6)
        ctk.CTkButton(botoes, text="Excluir/Desativar", command=self.excluir).pack(side="left", padx=6)
        ctk.CTkButton(botoes, text="Atualizar Lista", command=self.carregar_empresas).pack(side="left", padx=6)
        ctk.CTkButton(botoes, text="Importar Empresas", command=self.importar_empresas).pack(side="left", padx=6)

        tabela_frame = ctk.CTkFrame(self)
        tabela_frame.pack(fill="both", expand=True, padx=20, pady=15)

        colunas = ("cnpj", "codigo", "razao", "fantasia", "papeis")
        self.tree = ttk.Treeview(tabela_frame, columns=colunas, show="headings", height=14)

        self.tree.heading("cnpj", text="CNPJ")
        self.tree.heading("codigo", text="Código Unidade")
        self.tree.heading("razao", text="Razão Social")
        self.tree.heading("fantasia", text="Nome Fantasia")
        self.tree.heading("papeis", text="Papéis")

        self.tree.column("cnpj", width=160)
        self.tree.column("codigo", width=120)
        self.tree.column("razao", width=360)
        self.tree.column("fantasia", width=220)
        self.tree.column("papeis", width=280)

        self.tree.pack(fill="both", expand=True, padx=10, pady=10)
        self.tree.bind("<<TreeviewSelect>>", self.selecionar)

    def _campo(self, parent, label, row):
        ctk.CTkLabel(parent, text=label).grid(row=row, column=0, padx=10, pady=6, sticky="w")
        entry = ctk.CTkEntry(parent, width=480)
        entry.grid(row=row, column=1, padx=10, pady=6, sticky="w")
        return entry

    def _papeis_selecionados(self):
        papeis = []
        if self.var_gerador.get():
            papeis.append("GERADOR")
        if self.var_transportador.get():
            papeis.append("TRANSPORTADOR")
        if self.var_destinador.get():
            papeis.append("DESTINADOR")
        if self.var_armazenador.get():
            papeis.append("ARMAZENADOR_TEMPORARIO")
        return papeis

    def salvar(self):
        try:
            papeis = self._papeis_selecionados()

            if not papeis:
                messagebox.showwarning("Atenção", "Selecione ao menos um papel para a empresa.")
                return

            salvar_empresa_sinir(
                cnpj=self.cnpj.get(),
                codigo_unidade=self.codigo.get(),
                razao_social=self.razao.get(),
                nome_fantasia=self.fantasia.get(),
                papeis=papeis,
            )

            self.log_callback("Empresa SINIR salva com sucesso.")
            self.carregar_empresas()
            self.limpar()

        except Exception as e:
            messagebox.showerror("Erro", str(e))

    def carregar_empresas(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        for row in listar_empresas_sinir():
            self.tree.insert(
                "",
                "end",
                values=(
                    row["cnpj"],
                    row["codigo_unidade"],
                    row["razao_social"],
                    row["nome_fantasia"],
                    row["papeis"] or "",
                ),
            )

    def selecionar(self, _event=None):
        sel = self.tree.selection()
        if not sel:
            return

        cnpj, codigo, razao, fantasia, papeis = self.tree.item(sel[0], "values")

        self.limpar()
        self.cnpj.insert(0, cnpj)
        self.codigo.insert(0, codigo)
        self.razao.insert(0, razao)
        self.fantasia.insert(0, fantasia)

        papeis_set = {p.strip().upper() for p in str(papeis).split(",") if p.strip()}

        self.var_gerador.set("GERADOR" in papeis_set)
        self.var_transportador.set("TRANSPORTADOR" in papeis_set)
        self.var_destinador.set("DESTINADOR" in papeis_set)
        self.var_armazenador.set("ARMAZENADOR_TEMPORARIO" in papeis_set)

    def limpar(self):
        self.cnpj.delete(0, "end")
        self.codigo.delete(0, "end")
        self.razao.delete(0, "end")
        self.fantasia.delete(0, "end")
        self.var_gerador.set(False)
        self.var_transportador.set(False)
        self.var_destinador.set(False)
        self.var_armazenador.set(False)

    def importar_empresas(self):
        caminho = filedialog.askopenfilename(
            title="Selecionar arquivo de empresas SINIR",
            filetypes=[("Arquivos suportados", "*.xlsx *.xls *.json"), ("Planilhas Excel", "*.xlsx *.xls"), ("JSON", "*.json")]
        )

        if not caminho:
            return

        try:
            resultado = importar_empresas(caminho)
            self.carregar_empresas()

            total = resultado["total"]
            importados = resultado["importados"]
            erros = resultado["erros"]

            msg = f"Importação concluída.\n\nTotal de linhas: {total}\nImportados: {importados}\nErros: {len(erros)}"

            if erros:
                amostra = "\n".join(erros[:10])
                msg += f"\n\nPrimeiros erros:\n{amostra}"
                if len(erros) > 10:
                    msg += f"\n... e mais {len(erros) - 10} erro(s)."

            self.log_callback(f"Empresas importadas: {importados}/{total}. Erros: {len(erros)}")
            messagebox.showinfo("Importação de Empresas", msg)

        except EmpresaImporterError as e:
            messagebox.showerror("Erro na importação", str(e))
        except Exception as e:
            messagebox.showerror("Erro inesperado", str(e))


    def excluir(self):
        if not self.cnpj.get() or not self.codigo.get():
            messagebox.showwarning("Atenção", "Selecione uma empresa para excluir.")
            return

        if not messagebox.askyesno("Confirmar", "Deseja desativar esta empresa e todos os seus papéis?"):
            return

        desativar_empresa_sinir(self.cnpj.get(), self.codigo.get())
        self.log_callback("Empresa SINIR desativada.")
        self.carregar_empresas()
        self.limpar()