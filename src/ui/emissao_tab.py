import json
import customtkinter as ctk
from tkinter import ttk, filedialog, messagebox
from datetime import datetime

from src.excel_loader import carregar_planilha_lote, ExcelLoaderError
from src.database import (
    listar_empresas_sinir,
    listar_residuos_api,
    conectar,
    criar_tabelas_sincronizacao,
)
from src.mtr_payload import montar_lote_payload, MtrPayloadError
from src.settings import carregar_configuracoes_api
from src.api_sinir import SinirApi, SinirApiError
from src.emissao_service import emitir_lote_e_baixar_pdfs, EmissaoServiceError


class EmissaoTab(ctk.CTkFrame):
    def __init__(self, master, log_callback=None):
        super().__init__(master)
        self.log_callback = log_callback or (lambda msg: None)
        self.registros = []
        self.destinadores = []
        self.transportadores = []
        self.residuos_lote = []
        self.payload_atual = None
        self.residuo_atual_json = {}

        self.opcoes_unidades = []
        self.opcoes_estados = []
        self.opcoes_classes = []
        self.opcoes_acondicionamentos = []
        self.opcoes_tratamentos = []

        self._montar_tela()
        self.carregar_empresas_lote()
        self.carregar_opcoes_sinir()

    def _montar_tela(self):
        ctk.CTkLabel(
            self,
            text="Emissão em Lote - Assistente",
            font=("Arial", 22, "bold"),
        ).pack(pady=10)

        # =========================================================
        # ETAPA 1 - IMPORTAÇÃO
        # =========================================================
        etapa1 = ctk.CTkFrame(self)
        etapa1.pack(fill="x", padx=20, pady=6)

        ctk.CTkLabel(
            etapa1,
            text="Etapa 1 - Importar Planilha",
            font=("Arial", 15, "bold"),
        ).pack(anchor="w", padx=10, pady=(8, 2))

        topo = ctk.CTkFrame(etapa1)
        topo.pack(fill="x", padx=10, pady=4)

        self.caminho_excel = ctk.CTkEntry(topo, width=650)
        self.caminho_excel.pack(side="left", padx=6, pady=6)

        ctk.CTkButton(topo, text="Selecionar Excel", command=self.selecionar_excel).pack(side="left", padx=6)
        ctk.CTkButton(topo, text="Importar", command=self.importar_excel).pack(side="left", padx=6)

        self.resumo = ctk.CTkLabel(etapa1, text="Nenhuma planilha importada.")
        self.resumo.pack(anchor="w", padx=16, pady=(0, 6))

        # =========================================================
        # ETAPA 2 - DADOS DO LOTE
        # =========================================================
        etapa2 = ctk.CTkFrame(self)
        etapa2.pack(fill="x", padx=20, pady=6)

        ctk.CTkLabel(
            etapa2,
            text="Etapa 2 - Dados do Lote",
            font=("Arial", 15, "bold"),
        ).grid(row=0, column=0, columnspan=4, sticky="w", padx=10, pady=(8, 4))

        ctk.CTkLabel(etapa2, text="Destinador").grid(row=1, column=0, sticky="w", padx=10, pady=4)
        self.destinador_var = ctk.StringVar(value="")
        self.destinador_menu = ctk.CTkOptionMenu(etapa2, variable=self.destinador_var, values=[""], width=430)
        self.destinador_menu.grid(row=1, column=1, sticky="w", padx=10, pady=4)

        ctk.CTkLabel(etapa2, text="Transportador").grid(row=1, column=2, sticky="w", padx=10, pady=4)
        self.transportador_var = ctk.StringVar(value="")
        self.transportador_menu = ctk.CTkOptionMenu(etapa2, variable=self.transportador_var, values=[""], width=430)
        self.transportador_menu.grid(row=1, column=3, sticky="w", padx=10, pady=4)

        self.responsavel = self._campo_grid(etapa2, "Nome Responsável", 2, 0, width=300)
        self.motorista = self._campo_grid(etapa2, "Motorista", 2, 2, width=300)
        self.placa = self._campo_grid(etapa2, "Placa", 3, 0, width=160)
        self.data_expedicao = self._campo_grid(etapa2, "Data Expedição", 3, 2, width=160)
        self.data_expedicao.insert(0, datetime.now().strftime("%d/%m/%Y"))

        ctk.CTkButton(
            etapa2,
            text="Atualizar Empresas",
            command=self.carregar_empresas_lote,
        ).grid(row=4, column=0, padx=10, pady=6, sticky="w")

        ctk.CTkButton(
            etapa2,
            text="Validar Lote",
            command=self.validar_lote,
        ).grid(row=4, column=1, padx=10, pady=6, sticky="w")

        # =========================================================
        # ETAPA 3 - RESÍDUOS DO LOTE
        # =========================================================
        etapa3 = ctk.CTkFrame(self)
        etapa3.pack(fill="x", padx=20, pady=6)

        ctk.CTkLabel(
            etapa3,
            text="Etapa 3 - Resíduos do Lote",
            font=("Arial", 15, "bold"),
        ).grid(row=0, column=0, columnspan=8, sticky="w", padx=10, pady=(8, 4))

        self.codigo_residuo = self._campo_grid(etapa3, "Código IBAMA", 1, 0, width=120)
        self.quantidade_residuo = self._campo_grid(etapa3, "Quantidade", 1, 2, width=100)
        self.quantidade_residuo.insert(0, "0.5")

        ctk.CTkButton(
            etapa3,
            text="Buscar",
            command=self.buscar_residuo,
            width=80,
        ).grid(row=1, column=4, padx=6, pady=4, sticky="w")

        self.descricao_residuo = self._campo_grid(etapa3, "Descrição", 2, 0, width=620)

        self.unidade_var = ctk.StringVar(value="Selecione")
        self.estado_var = ctk.StringVar(value="Selecione")
        self.classe_var = ctk.StringVar(value="Selecione")
        self.acondicionamento_var = ctk.StringVar(value="Selecione")
        self.tratamento_var = ctk.StringVar(value="Selecione")

        self.unidade_menu = self._combo_grid(etapa3, "Unidade", self.unidade_var, 3, 0, width=220)
        self.estado_menu = self._combo_grid(etapa3, "Estado Físico", self.estado_var, 3, 2, width=220)
        self.classe_menu = self._combo_grid(etapa3, "Classe", self.classe_var, 3, 4, width=220)

        self.acondicionamento_menu = self._combo_grid(etapa3, "Acondicionamento", self.acondicionamento_var, 4, 0, width=300)
        self.tratamento_menu = self._combo_grid(etapa3, "Tratamento", self.tratamento_var, 4, 2, width=300)

        self.numero_onu = self._campo_grid(etapa3, "Número ONU", 5, 0, width=120)
        self.classe_risco = self._campo_grid(etapa3, "Classe Risco", 5, 2, width=120)
        self.nome_embarque = self._campo_grid(etapa3, "Nome Embarque", 5, 4, width=260)
        self.grupo_embalagem = self._campo_grid(etapa3, "Grupo Embalagem", 6, 0, width=120)

        ctk.CTkButton(
            etapa3,
            text="Adicionar Resíduo",
            command=self.adicionar_residuo,
        ).grid(row=6, column=2, padx=10, pady=6, sticky="w")

        ctk.CTkButton(
            etapa3,
            text="Limpar Resíduos",
            command=self.limpar_residuos,
        ).grid(row=6, column=3, padx=10, pady=6, sticky="w")

        ctk.CTkButton(
            etapa3,
            text="Gerar Payload",
            command=self.gerar_payload,
        ).grid(row=6, column=4, padx=10, pady=6, sticky="w")

        ctk.CTkButton(
            etapa3,
            text="Emitir MTRs",
            command=self.emitir_mtrs,
        ).grid(row=6, column=5, padx=10, pady=6, sticky="w")

        residuos_frame = ctk.CTkFrame(etapa3)
        residuos_frame.grid(row=7, column=0, columnspan=8, sticky="ew", padx=10, pady=6)

        col_res = ("codigo", "descricao", "quantidade", "unidade", "estado", "classe", "acond", "trat")
        self.tree_residuos = ttk.Treeview(residuos_frame, columns=col_res, show="headings", height=4)

        self.tree_residuos.heading("codigo", text="Código")
        self.tree_residuos.heading("descricao", text="Descrição")
        self.tree_residuos.heading("quantidade", text="Qtd")
        self.tree_residuos.heading("unidade", text="Unidade")
        self.tree_residuos.heading("estado", text="Estado")
        self.tree_residuos.heading("classe", text="Classe")
        self.tree_residuos.heading("acond", text="Acond.")
        self.tree_residuos.heading("trat", text="Tratamento")

        self.tree_residuos.column("codigo", width=90)
        self.tree_residuos.column("descricao", width=360)
        self.tree_residuos.column("quantidade", width=70)
        self.tree_residuos.column("unidade", width=120)
        self.tree_residuos.column("estado", width=120)
        self.tree_residuos.column("classe", width=120)
        self.tree_residuos.column("acond", width=160)
        self.tree_residuos.column("trat", width=180)

        self.tree_residuos.pack(fill="x", expand=True, padx=6, pady=6)

        # =========================================================
        # TABELA DOS GERADORES
        # =========================================================
        tabela_frame = ctk.CTkFrame(self)
        tabela_frame.pack(fill="both", expand=True, padx=20, pady=8)

        colunas = ("linha", "cnpj", "razao", "unidade", "ordem", "mtr", "status", "pdf", "erro")
        self.tree = ttk.Treeview(tabela_frame, columns=colunas, show="headings")

        self.tree.heading("linha", text="Linha")
        self.tree.heading("cnpj", text="CNPJ")
        self.tree.heading("razao", text="Razão Social")
        self.tree.heading("unidade", text="Unidade SINIR")
        self.tree.heading("ordem", text="Ordem Coleta")
        self.tree.heading("mtr", text="Nº MTR")
        self.tree.heading("status", text="Status")
        self.tree.heading("pdf", text="PDF")
        self.tree.heading("erro", text="Erro")

        self.tree.column("linha", width=60)
        self.tree.column("cnpj", width=150)
        self.tree.column("razao", width=360)
        self.tree.column("unidade", width=120)
        self.tree.column("ordem", width=130)
        self.tree.column("mtr", width=150)
        self.tree.column("status", width=120)
        self.tree.column("pdf", width=300)
        self.tree.column("erro", width=420)

        self.tree.pack(fill="both", expand=True, padx=10, pady=10)

    def _campo_grid(self, parent, label, row, col, width=240):
        ctk.CTkLabel(parent, text=label).grid(row=row, column=col, sticky="w", padx=10, pady=4)
        entry = ctk.CTkEntry(parent, width=width)
        entry.grid(row=row, column=col + 1, sticky="w", padx=10, pady=4)
        return entry

    def _combo_grid(self, parent, label, variable, row, col, width=240):
        ctk.CTkLabel(parent, text=label).grid(row=row, column=col, sticky="w", padx=10, pady=4)
        combo = ctk.CTkOptionMenu(parent, variable=variable, values=["Selecione"], width=width)
        combo.grid(row=row, column=col + 1, sticky="w", padx=10, pady=4)
        return combo

    def _rotulo_empresa(self, empresa):
        return f'{empresa["razao_social"]} | CNPJ {empresa["cnpj"]} | Unidade {empresa["codigo_unidade"]}'

    def _rotulo_opcao(self, item):
        return f'{item["descricao"]} | Código {item["codigo"]}'

    def _codigo_opcao(self, valor):
        if not valor or valor == "Selecione":
            return None

        if "| Código " in valor:
            return int(valor.rsplit("| Código ", 1)[1].strip())

        return None

    def _descricao_opcao(self, valor):
        if not valor or valor == "Selecione":
            return ""

        return valor.split("| Código ", 1)[0].strip()


    def _gre_codigo_grupo_embalagem(self, valor):
        texto = str(valor or "").strip().upper()
        if not texto:
            return None

        # Aceita preenchimento manual como I, II, III ou 1, 2, 3.
        mapa = {
            "1": 1,
            "I": 1,
            "2": 2,
            "II": 2,
            "3": 3,
            "III": 3,
        }

        return mapa.get(texto)

    def _listar_opcoes_sinir(self, tabela):
        tabelas_permitidas = {
            "sinir_unidades_medida",
            "sinir_estados_fisicos",
            "sinir_classes",
            "sinir_acondicionamentos",
            "sinir_tratamentos",
        }

        if tabela not in tabelas_permitidas:
            raise ValueError("Tabela de opções inválida.")

        criar_tabelas_sincronizacao()

        with conectar() as conn:
            rows = conn.execute(f"""
                SELECT codigo, descricao
                FROM {tabela}
                ORDER BY descricao
            """).fetchall()

        return [dict(row) for row in rows]

    def carregar_opcoes_sinir(self):
        self.opcoes_unidades = self._listar_opcoes_sinir("sinir_unidades_medida")
        self.opcoes_estados = self._listar_opcoes_sinir("sinir_estados_fisicos")
        self.opcoes_classes = self._listar_opcoes_sinir("sinir_classes")
        self.opcoes_acondicionamentos = self._listar_opcoes_sinir("sinir_acondicionamentos")
        self.opcoes_tratamentos = self._listar_opcoes_sinir("sinir_tratamentos")

        self._atualizar_combo(self.unidade_menu, self.unidade_var, self.opcoes_unidades)
        self._atualizar_combo(self.estado_menu, self.estado_var, self.opcoes_estados)
        self._atualizar_combo(self.classe_menu, self.classe_var, self.opcoes_classes)
        self._atualizar_combo(self.acondicionamento_menu, self.acondicionamento_var, self.opcoes_acondicionamentos)
        self._atualizar_combo(self.tratamento_menu, self.tratamento_var, self.opcoes_tratamentos)

    def _atualizar_combo(self, combo, variable, opcoes):
        valores = [self._rotulo_opcao(o) for o in opcoes] or ["Selecione"]
        combo.configure(values=valores)
        variable.set(valores[0])

    def _selecionar_opcao_por_codigo(self, variable, opcoes, codigo):
        if codigo is None or codigo == "":
            return

        codigo_str = str(codigo).strip()

        for item in opcoes:
            if str(item.get("codigo")) == codigo_str:
                variable.set(self._rotulo_opcao(item))
                return

    def carregar_empresas_lote(self):
        self.destinadores = listar_empresas_sinir(papel="DESTINADOR")
        self.transportadores = listar_empresas_sinir(papel="TRANSPORTADOR")

        destinador_values = [self._rotulo_empresa(e) for e in self.destinadores] or ["Nenhum destinador cadastrado"]
        transportador_values = [self._rotulo_empresa(e) for e in self.transportadores] or ["Nenhum transportador cadastrado"]

        self.destinador_menu.configure(values=destinador_values)
        self.transportador_menu.configure(values=transportador_values)

        self.destinador_var.set(destinador_values[0])
        self.transportador_var.set(transportador_values[0])

    def _empresa_selecionada(self, lista_empresas, valor):
        for empresa in lista_empresas:
            if self._rotulo_empresa(empresa) == valor:
                return empresa
        return None

    def selecionar_excel(self):
        caminho = filedialog.askopenfilename(
            title="Selecionar planilha do lote",
            filetypes=[("Planilhas Excel", "*.xlsx *.xls")]
        )
        if caminho:
            self.caminho_excel.delete(0, "end")
            self.caminho_excel.insert(0, caminho)

    def importar_excel(self):
        caminho = self.caminho_excel.get().strip()

        if not caminho:
            messagebox.showwarning("Atenção", "Selecione uma planilha.")
            return

        try:
            self.registros = carregar_planilha_lote(caminho)
            self._carregar_tabela()

            total = len(self.registros)
            validos = sum(1 for r in self.registros if r["valido"])
            invalidos = total - validos

            self.resumo.configure(
                text=f"Registros: {total} | Válidos: {validos} | Inválidos: {invalidos}"
            )

            self.log_callback(f"Planilha importada: {total} registros, {validos} válidos.")

        except ExcelLoaderError as e:
            messagebox.showerror("Erro na importação", str(e))
        except Exception as e:
            messagebox.showerror("Erro inesperado", str(e))


    def _buscar_dados_json_residuo_db(self, codigo_ibama):
        codigo = str(codigo_ibama or "").strip()
        if not codigo:
            return {}

        criar_tabelas_sincronizacao()

        with conectar() as conn:
            row = conn.execute("""
                SELECT dados_json
                FROM sinir_residuos_api
                WHERE codigo_ibama = ?
                LIMIT 1
            """, (codigo,)).fetchone()

        if not row:
            return {}

        try:
            dados = json.loads(row["dados_json"] or "{}")
            return dados if isinstance(dados, dict) else {}
        except Exception:
            return {}

    def _extrair_gre_codigo(self, codigo_ibama, dados_json=None):
        """
        Mantido apenas por compatibilidade.
        Não derivar greCodigo pelo código IBAMA.
        greCodigo é Grupo de EmbalagemEntity.
        """
        dados_json = dados_json or {}
        valor = dados_json.get("greCodigo")
        if valor not in (None, "", 0, "0"):
            try:
                return int(valor)
            except Exception:
                return None
        return None

    def buscar_residuo(self):
        codigo = self.codigo_residuo.get().strip()

        if not codigo:
            messagebox.showwarning("Atenção", "Informe o Código IBAMA do resíduo.")
            return

        encontrados = listar_residuos_api(codigo, limite=20)

        exato = None
        for r in encontrados:
            if str(r["codigo_ibama"]).strip() == codigo:
                exato = r
                break

        residuo = exato or (encontrados[0] if encontrados else None)

        if not residuo:
            messagebox.showwarning("Não encontrado", "Resíduo não encontrado na base sincronizada.")
            return

        self.codigo_residuo.delete(0, "end")
        self.codigo_residuo.insert(0, residuo["codigo_ibama"])

        self.descricao_residuo.delete(0, "end")
        self.descricao_residuo.insert(0, residuo["descricao"])

        # Se o SINIR trouxer códigos no JSON bruto do resíduo, preenche automaticamente.
        # Caso listar_residuos_api() não traga dados_json, buscamos diretamente no SQLite.
        self.residuo_atual_json = {}
        try:
            dados = json.loads(residuo.get("dados_json") or "{}")
            self.residuo_atual_json = dados if isinstance(dados, dict) else {}
        except Exception:
            self.residuo_atual_json = {}

        if not self.residuo_atual_json:
            self.residuo_atual_json = self._buscar_dados_json_residuo_db(residuo["codigo_ibama"])

        # Não derivar greCodigo pelo IBAMA.
        # O greCodigo será definido pelo Grupo de Embalagem informado quando aplicável.

        self._selecionar_opcao_por_codigo(self.unidade_var, self.opcoes_unidades, self.residuo_atual_json.get("uniCodigo"))
        self._selecionar_opcao_por_codigo(self.estado_var, self.opcoes_estados, self.residuo_atual_json.get("tieCodigo"))
        self._selecionar_opcao_por_codigo(self.classe_var, self.opcoes_classes, self.residuo_atual_json.get("claCodigo"))
        self._selecionar_opcao_por_codigo(self.acondicionamento_var, self.opcoes_acondicionamentos, self.residuo_atual_json.get("tiaCodigo"))
        self._selecionar_opcao_por_codigo(self.tratamento_var, self.opcoes_tratamentos, self.residuo_atual_json.get("traCodigo"))

        self.log_callback(f"Resíduo localizado: {residuo['codigo_ibama']} - {residuo['descricao']}")

    def adicionar_residuo(self):
        try:
            codigo = self.codigo_residuo.get().strip()
            descricao = self.descricao_residuo.get().strip()
            quantidade = float(str(self.quantidade_residuo.get()).replace(",", "."))

            uni_codigo = self._codigo_opcao(self.unidade_var.get())
            tie_codigo = self._codigo_opcao(self.estado_var.get())
            cla_codigo = self._codigo_opcao(self.classe_var.get())
            tia_codigo = self._codigo_opcao(self.acondicionamento_var.get())
            tra_codigo = self._codigo_opcao(self.tratamento_var.get())

            if not codigo:
                raise ValueError("Informe o Código IBAMA.")

            if not descricao:
                raise ValueError("Busque o resíduo antes de adicionar.")

            if not uni_codigo:
                raise ValueError("Selecione a unidade de medida.")

            if not tie_codigo:
                raise ValueError("Selecione o estado físico.")

            if not cla_codigo:
                raise ValueError("Selecione a classe.")

            if not tia_codigo:
                raise ValueError("Selecione o acondicionamento.")

            if not tra_codigo:
                raise ValueError("Selecione o tratamento.")

            res_codigo = self.residuo_atual_json.get("resCodigo")
            codigo_gerado = self.residuo_atual_json.get("codigoGerado")

            grupo_embalagem_txt = self.grupo_embalagem.get().strip()
            gre_codigo = self._gre_codigo_grupo_embalagem(grupo_embalagem_txt)

            # Para resíduos Classe I/perigosos, Grupo de Embalagem é obrigatório.
            # A API usa greCodigo como referência da entidade GrupoEmbalagemEntity.
            codigo_tem_asterisco = "*" in codigo
            classe_i = int(cla_codigo) == 1

            if (codigo_tem_asterisco or classe_i) and not gre_codigo:
                raise ValueError(
                    "Para resíduo Classe I/perigoso, informe Grupo Embalagem como I, II ou III."
                )

            residuo = {
                "greCodigo": gre_codigo,
                "resCodigo": res_codigo,
                "codigoGerado": codigo_gerado,
                "resCodigoIbama": codigo,
                "marDescricaoInterna": descricao,
                "marQuantidade": quantidade,
                "uniCodigo": uni_codigo,
                "tieCodigo": tie_codigo,
                "claCodigo": cla_codigo,
                "tiaCodigo": tia_codigo,
                "traCodigo": tra_codigo,
                "marNumeroONU": self.numero_onu.get().strip(),
                "marClasseRisco": self.classe_risco.get().strip(),
                "marNomeEmbarque": self.nome_embarque.get().strip(),
                "marGrupoEmbalagem": self.grupo_embalagem.get().strip(),
                "_display_unidade": self._descricao_opcao(self.unidade_var.get()),
                "_display_estado": self._descricao_opcao(self.estado_var.get()),
                "_display_classe": self._descricao_opcao(self.classe_var.get()),
                "_display_acond": self._descricao_opcao(self.acondicionamento_var.get()),
                "_display_trat": self._descricao_opcao(self.tratamento_var.get()),
            }

            self.residuos_lote.append(residuo)
            self._carregar_residuos_lote()
            self.log_callback(f"Resíduo adicionado ao lote: {codigo}")

        except Exception as e:
            messagebox.showerror("Erro ao adicionar resíduo", str(e))

    def limpar_residuos(self):
        self.residuos_lote = []
        self._carregar_residuos_lote()

    def _carregar_residuos_lote(self):
        for item in self.tree_residuos.get_children():
            self.tree_residuos.delete(item)

        for r in self.residuos_lote:
            self.tree_residuos.insert(
                "",
                "end",
                values=(
                    r["resCodigoIbama"],
                    r.get("marDescricaoInterna", ""),
                    r["marQuantidade"],
                    r.get("_display_unidade", r["uniCodigo"]),
                    r.get("_display_estado", r["tieCodigo"]),
                    r.get("_display_classe", r["claCodigo"]),
                    r.get("_display_acond", r["tiaCodigo"]),
                    r.get("_display_trat", r["traCodigo"]),
                ),
            )

    def _dados_destinador_transportador(self):
        destinador = self._empresa_selecionada(self.destinadores, self.destinador_var.get())
        transportador = self._empresa_selecionada(self.transportadores, self.transportador_var.get())

        if not destinador:
            raise ValueError("Selecione um destinador válido.")

        if not transportador:
            raise ValueError("Selecione um transportador válido.")

        return (
            {
                "cnpj": destinador["cnpj"],
                "unidade": destinador["codigo_unidade"],
            },
            {
                "cnpj": transportador["cnpj"],
                "unidade": transportador["codigo_unidade"],
            }
        )

    def _montar_payload_atual(self):
        destinador, transportador = self._dados_destinador_transportador()

        return montar_lote_payload(
            registros=self.registros,
            transportador=transportador,
            destinador=destinador,
            residuos=self.residuos_lote,
            nome_responsavel=self.responsavel.get(),
            data_expedicao=self.data_expedicao.get(),
            nome_motorista=self.motorista.get(),
            placa_veiculo=self.placa.get(),
        )

    def gerar_payload(self):
        if not self.validar_lote():
            return

        try:
            payload = self._montar_payload_atual()
            self.payload_atual = payload

            caminho = filedialog.asksaveasfilename(
                title="Salvar payload JSON",
                defaultextension=".json",
                filetypes=[("JSON", "*.json")]
            )

            if not caminho:
                return

            with open(caminho, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)

            self.log_callback(f"Payload gerado com {len(payload)} MTR(s): {caminho}")
            messagebox.showinfo("Payload Gerado", f"Payload gerado com {len(payload)} MTR(s).")

        except MtrPayloadError as e:
            messagebox.showerror("Erro no payload", str(e))
        except Exception as e:
            messagebox.showerror("Erro inesperado", str(e))

    def emitir_mtrs(self):
        if not self.validar_lote():
            return

        try:
            payload = self._montar_payload_atual()
            self.payload_atual = payload
        except Exception as e:
            messagebox.showerror("Erro ao montar payload", str(e))
            return

        pasta = filedialog.askdirectory(title="Selecione a pasta para salvar os PDFs dos MTRs")
        if not pasta:
            return

        total = len(payload)
        resposta = messagebox.askyesno(
            "Confirmar emissão REAL no SINIR",
            f"Esta operação emitirá {total} MTR(s) reais no SINIR e salvará os PDFs na pasta selecionada.\n\nDeseja continuar?"
        )
        if not resposta:
            return

        try:
            cfg = carregar_configuracoes_api()
            api = SinirApi(cfg.base_url, cfg.cpf_cnpj, cfg.senha, cfg.unidade)

            self._marcar_todos_validos_status("Enviando", "", "")
            self.update_idletasks()

            def progresso(evento):
                if evento.get("tipo") == "manifesto":
                    self._atualizar_status_por_oc(
                        ordem_coleta=evento.get("ordem_coleta", ""),
                        numero_mtr=evento.get("numero_mtr", ""),
                        status=evento.get("status", ""),
                        pdf_path=evento.get("pdf_path", ""),
                        erro=evento.get("mensagem", ""),
                    )
                    self.update_idletasks()
                elif evento.get("tipo") == "status":
                    self.log_callback(evento.get("mensagem", ""))

            resultado = emitir_lote_e_baixar_pdfs(
                api=api,
                payload=payload,
                registros=self.registros,
                pasta_destino=pasta,
                progress_callback=progresso,
            )

            resumo = (
                f"Emissão concluída.\n\n"
                f"Total: {resultado['total']}\n"
                f"Concluídos com PDF: {resultado['concluidos']}\n"
                f"Erros de emissão: {resultado['erros']}\n"
                f"Pendentes de PDF: {resultado['pendentes_pdf']}"
            )
            self.log_callback(resumo.replace("\n", " | "))
            messagebox.showinfo("Emissão de MTRs", resumo)

        except (SinirApiError, EmissaoServiceError, MtrPayloadError) as e:
            messagebox.showerror("Erro na emissão", str(e))
        except Exception as e:
            messagebox.showerror("Erro inesperado", str(e))

    def _marcar_todos_validos_status(self, status, numero_mtr="", erro=""):
        for r in self.registros:
            if r.get("valido"):
                r["status_emissao"] = status
                r["numero_mtr"] = numero_mtr
                r["pdf_path"] = ""
                r["erro_emissao"] = erro
        self._carregar_tabela()

    def _atualizar_status_por_oc(self, ordem_coleta, numero_mtr="", status="", pdf_path="", erro=""):
        oc = "".join(filter(str.isdigit, str(ordem_coleta or "")))
        for r in self.registros:
            if "".join(filter(str.isdigit, str(r.get("ordem_coleta") or ""))) == oc:
                if numero_mtr:
                    r["numero_mtr"] = numero_mtr
                if status:
                    r["status_emissao"] = status
                if pdf_path:
                    r["pdf_path"] = pdf_path
                if erro:
                    r["erro_emissao"] = erro
                break
        self._carregar_tabela()

    def validar_lote(self):
        erros = []

        if not self.registros:
            erros.append("Importe uma planilha antes de validar.")

        registros_invalidos = [r for r in self.registros if not r.get("valido")]
        if registros_invalidos:
            erros.append(f"Existem {len(registros_invalidos)} registro(s) inválido(s) na planilha.")

        destinador = self._empresa_selecionada(self.destinadores, self.destinador_var.get())
        if not destinador:
            erros.append("Selecione um destinador válido.")

        transportador = self._empresa_selecionada(self.transportadores, self.transportador_var.get())
        if not transportador:
            erros.append("Selecione um transportador válido.")

        if not self.responsavel.get().strip():
            erros.append("Informe o nome do responsável.")

        if not self.data_expedicao.get().strip():
            erros.append("Informe a data de expedição.")

        if not self.residuos_lote:
            erros.append("Adicione ao menos um resíduo ao lote.")

        if erros:
            messagebox.showwarning("Validação do Lote", "\n".join(erros))
            return False

        resumo = (
            "Lote validado com sucesso.\n\n"
            f"Geradores válidos: {len(self.registros)}\n"
            f"Resíduos no lote: {len(self.residuos_lote)}\n"
            f"Destinador: {destinador['razao_social']} | Unidade {destinador['codigo_unidade']}\n"
            f"Transportador: {transportador['razao_social']} | Unidade {transportador['codigo_unidade']}\n"
            f"Responsável: {self.responsavel.get().strip()}"
        )

        self.log_callback("Lote validado com sucesso.")
        messagebox.showinfo("Validação do Lote", resumo)
        return True

    def _carregar_tabela(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        for r in self.registros:
            status = "OK" if r["valido"] else "ERRO"
            self.tree.insert(
                "",
                "end",
                values=(
                    r["linha"],
                    r["cnpj"],
                    r.get("razao_social", ""),
                    r.get("unidade_sinir", ""),
                    r["ordem_coleta"],
                    r.get("numero_mtr", ""),
                    r.get("status_emissao", status),
                    r.get("pdf_path", ""),
                    r.get("erro_emissao", r["erro"]),
                ),
            )
