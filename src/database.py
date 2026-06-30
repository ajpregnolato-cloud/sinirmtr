from pathlib import Path
import sqlite3
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "mtr_sinir.db"


def agora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def conectar():
    DATA_DIR.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def normalizar_cnpj(valor: str) -> str:
    return "".join(filter(str.isdigit, str(valor or "")))


def inicializar_banco():
    with conectar() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS configuracoes_api (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            base_url TEXT NOT NULL DEFAULT 'https://admin.sinir.gov.br/api',
            cpf_cnpj TEXT NOT NULL DEFAULT '',
            unidade TEXT NOT NULL DEFAULT '',
            senha TEXT NOT NULL DEFAULT '',
            token TEXT NOT NULL DEFAULT '',
            token_expira_em TEXT NOT NULL DEFAULT '',
            atualizado_em TEXT NOT NULL DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS empresas_sinir (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cnpj TEXT NOT NULL,
            codigo_unidade INTEGER NOT NULL,
            razao_social TEXT NOT NULL DEFAULT '',
            nome_fantasia TEXT NOT NULL DEFAULT '',
            ativo INTEGER NOT NULL DEFAULT 1,
            criado_em TEXT NOT NULL,
            atualizado_em TEXT NOT NULL,
            UNIQUE(cnpj, codigo_unidade)
        );

        CREATE TABLE IF NOT EXISTS empresa_papeis (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            empresa_id INTEGER NOT NULL,
            papel TEXT NOT NULL,
            ativo INTEGER NOT NULL DEFAULT 1,
            criado_em TEXT NOT NULL,
            atualizado_em TEXT NOT NULL,
            UNIQUE(empresa_id, papel),
            FOREIGN KEY (empresa_id) REFERENCES empresas_sinir(id)
                ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS residuos_sinir (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo_ibama TEXT NOT NULL UNIQUE,
            descricao TEXT NOT NULL DEFAULT '',
            classe TEXT NOT NULL DEFAULT '',
            estado_fisico TEXT NOT NULL DEFAULT '',
            unidade_medida TEXT NOT NULL DEFAULT 'Tonelada',
            acondicionamento TEXT NOT NULL DEFAULT '',
            tratamento TEXT NOT NULL DEFAULT '',
            quantidade_padrao REAL NOT NULL DEFAULT 0,
            favorito INTEGER NOT NULL DEFAULT 0,
            uni_codigo INTEGER,
            tie_codigo INTEGER,
            cla_codigo INTEGER,
            tia_codigo INTEGER,
            tra_codigo INTEGER,
            numero_onu TEXT NOT NULL DEFAULT '',
            classe_risco TEXT NOT NULL DEFAULT '',
            nome_embarque TEXT NOT NULL DEFAULT '',
            grupo_embalagem TEXT NOT NULL DEFAULT '',
            ativo INTEGER NOT NULL DEFAULT 1,
            criado_em TEXT NOT NULL,
            atualizado_em TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS lotes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'rascunho',
            criado_em TEXT NOT NULL,
            atualizado_em TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS mtrs_emitidos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lote_id INTEGER,
            ordem_coleta TEXT NOT NULL,
            cnpj_gerador TEXT NOT NULL,
            unidade_gerador INTEGER NOT NULL,
            cnpj_transportador TEXT NOT NULL,
            unidade_transportador INTEGER NOT NULL,
            cnpj_destinador TEXT NOT NULL,
            unidade_destinador INTEGER NOT NULL,
            numero_mtr TEXT NOT NULL DEFAULT '',
            payload_enviado TEXT NOT NULL DEFAULT '',
            resposta_api TEXT NOT NULL DEFAULT '',
            caminho_pdf TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'pendente',
            mensagem_erro TEXT NOT NULL DEFAULT '',
            criado_em TEXT NOT NULL,
            atualizado_em TEXT NOT NULL,
            FOREIGN KEY (lote_id) REFERENCES lotes(id)
        );

        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nivel TEXT NOT NULL DEFAULT 'INFO',
            mensagem TEXT NOT NULL,
            criado_em TEXT NOT NULL
        );
        """)

        conn.execute("""
        INSERT OR IGNORE INTO configuracoes_api
        (id, atualizado_em)
        VALUES (1, ?)
        """, (agora(),))


def log(nivel: str, mensagem: str):
    with conectar() as conn:
        conn.execute(
            "INSERT INTO logs (nivel, mensagem, criado_em) VALUES (?, ?, ?)",
            (nivel.upper(), mensagem, agora())
        )


def salvar_empresa_sinir(
    cnpj,
    codigo_unidade,
    razao_social="",
    nome_fantasia="",
    papeis=None,
):
    cnpj_limpo = normalizar_cnpj(cnpj)

    if not cnpj_limpo:
        raise ValueError("CNPJ obrigatório.")

    if not str(codigo_unidade).strip():
        raise ValueError("Código da unidade SINIR obrigatório.")

    papeis = papeis or []
    papeis_norm = [
        str(p).upper().strip()
        for p in papeis
        if str(p or "").strip()
    ]

    data = agora()

    with conectar() as conn:
        conn.execute("""
            INSERT INTO empresas_sinir
                (cnpj, codigo_unidade, razao_social, nome_fantasia, ativo, criado_em, atualizado_em)
            VALUES (?, ?, ?, ?, 1, ?, ?)
            ON CONFLICT(cnpj, codigo_unidade) DO UPDATE SET
                razao_social = excluded.razao_social,
                nome_fantasia = excluded.nome_fantasia,
                ativo = 1,
                atualizado_em = excluded.atualizado_em
        """, (
            cnpj_limpo,
            int(codigo_unidade),
            str(razao_social or "").strip(),
            str(nome_fantasia or "").strip(),
            data,
            data,
        ))

        row = conn.execute("""
            SELECT id
            FROM empresas_sinir
            WHERE cnpj = ? AND codigo_unidade = ?
        """, (cnpj_limpo, int(codigo_unidade))).fetchone()

        empresa_id = row["id"]

        for papel in papeis_norm:
            conn.execute("""
                INSERT INTO empresa_papeis
                    (empresa_id, papel, ativo, criado_em, atualizado_em)
                VALUES (?, ?, 1, ?, ?)
                ON CONFLICT(empresa_id, papel) DO UPDATE SET
                    ativo = 1,
                    atualizado_em = excluded.atualizado_em
            """, (empresa_id, papel, data, data))

        return empresa_id


def listar_empresas_sinir(papel=None, somente_ativos=True):
    params = []
    sql = """
        SELECT
            e.id,
            e.cnpj,
            e.codigo_unidade,
            e.razao_social,
            e.nome_fantasia,
            e.ativo,
            GROUP_CONCAT(p.papel, ', ') AS papeis
        FROM empresas_sinir e
        LEFT JOIN empresa_papeis p
            ON p.empresa_id = e.id
            AND p.ativo = 1
        WHERE 1=1
    """

    if somente_ativos:
        sql += " AND e.ativo = 1"

    if papel:
        sql += """
            AND EXISTS (
                SELECT 1
                FROM empresa_papeis px
                WHERE px.empresa_id = e.id
                  AND px.papel = ?
                  AND px.ativo = 1
            )
        """
        params.append(str(papel).upper().strip())

    sql += """
        GROUP BY e.id
        ORDER BY e.razao_social, e.cnpj
    """

    with conectar() as conn:
        return [dict(row) for row in conn.execute(sql, params)]


def buscar_empresa_sinir(cnpj, codigo_unidade=None):
    cnpj_limpo = normalizar_cnpj(cnpj)
    params = [cnpj_limpo]

    sql = """
        SELECT
            e.id,
            e.cnpj,
            e.codigo_unidade,
            e.razao_social,
            e.nome_fantasia,
            e.ativo,
            GROUP_CONCAT(p.papel, ', ') AS papeis
        FROM empresas_sinir e
        LEFT JOIN empresa_papeis p
            ON p.empresa_id = e.id
            AND p.ativo = 1
        WHERE e.cnpj = ?
          AND e.ativo = 1
    """

    if codigo_unidade is not None and str(codigo_unidade).strip():
        sql += " AND e.codigo_unidade = ?"
        params.append(int(codigo_unidade))

    sql += """
        GROUP BY e.id
        ORDER BY e.id DESC
        LIMIT 1
    """

    with conectar() as conn:
        row = conn.execute(sql, params).fetchone()

    return dict(row) if row else None


def desativar_empresa_sinir(cnpj, codigo_unidade):
    cnpj_limpo = normalizar_cnpj(cnpj)
    data = agora()

    with conectar() as conn:
        row = conn.execute("""
            SELECT id
            FROM empresas_sinir
            WHERE cnpj = ? AND codigo_unidade = ?
        """, (cnpj_limpo, int(codigo_unidade))).fetchone()

        if not row:
            return

        empresa_id = row["id"]

        conn.execute("""
            UPDATE empresas_sinir
            SET ativo = 0, atualizado_em = ?
            WHERE id = ?
        """, (data, empresa_id))

        conn.execute("""
            UPDATE empresa_papeis
            SET ativo = 0, atualizado_em = ?
            WHERE empresa_id = ?
        """, (data, empresa_id))


# Compatibilidade temporária com a interface antiga de CadastrosTab.
# Depois vamos trocar a tela para trabalhar diretamente com empresas + checkboxes de papéis.
def salvar_unidade_sinir(cnpj, codigo_unidade, razao_social="", tipo="GERADOR"):
    return salvar_empresa_sinir(
        cnpj=cnpj,
        codigo_unidade=codigo_unidade,
        razao_social=razao_social,
        papeis=[tipo],
    )


def listar_unidades_sinir(tipo=None, somente_ativos=True):
    empresas = listar_empresas_sinir(papel=tipo, somente_ativos=somente_ativos)
    linhas = []

    for e in empresas:
        papeis = [
            p.strip()
            for p in str(e.get("papeis") or "").split(",")
            if p.strip()
        ]

        if tipo:
            tipos_para_exibir = [str(tipo).upper().strip()]
        else:
            tipos_para_exibir = papeis or [""]

        for papel in tipos_para_exibir:
            linhas.append({
                "id": e["id"],
                "cnpj": e["cnpj"],
                "codigo_unidade": e["codigo_unidade"],
                "razao_social": e["razao_social"],
                "tipo": papel,
                "ativo": e["ativo"],
            })

    return linhas


def apagar_unidade_sinir(cnpj, codigo_unidade, definitivo=False):
    # Nesta modelagem, apagar pela tela antiga desativa a empresa completa.
    # A tela será ajustada na próxima etapa para remover apenas papéis específicos.
    desativar_empresa_sinir(cnpj, codigo_unidade)


def buscar_unidade_sinir(cnpj):
    return buscar_empresa_sinir(cnpj)

def criar_tabelas_sincronizacao():
    with conectar() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS sinir_classes (
            codigo INTEGER PRIMARY KEY,
            descricao TEXT NOT NULL DEFAULT '',
            dados_json TEXT NOT NULL DEFAULT '',
            atualizado_em TEXT NOT NULL DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS sinir_unidades_medida (
            codigo INTEGER PRIMARY KEY,
            descricao TEXT NOT NULL DEFAULT '',
            dados_json TEXT NOT NULL DEFAULT '',
            atualizado_em TEXT NOT NULL DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS sinir_estados_fisicos (
            codigo INTEGER PRIMARY KEY,
            descricao TEXT NOT NULL DEFAULT '',
            dados_json TEXT NOT NULL DEFAULT '',
            atualizado_em TEXT NOT NULL DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS sinir_acondicionamentos (
            codigo INTEGER PRIMARY KEY,
            descricao TEXT NOT NULL DEFAULT '',
            dados_json TEXT NOT NULL DEFAULT '',
            atualizado_em TEXT NOT NULL DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS sinir_tratamentos (
            codigo INTEGER PRIMARY KEY,
            descricao TEXT NOT NULL DEFAULT '',
            dados_json TEXT NOT NULL DEFAULT '',
            atualizado_em TEXT NOT NULL DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS sinir_residuos_api (
            codigo_ibama TEXT PRIMARY KEY,
            descricao TEXT NOT NULL DEFAULT '',
            dados_json TEXT NOT NULL DEFAULT '',
            atualizado_em TEXT NOT NULL DEFAULT ''
        );
        """)


def salvar_lista_sinir(tabela, registros, campo_codigo, campo_descricao):
    import json

    criar_tabelas_sincronizacao()
    data = agora()

    with conectar() as conn:
        for item in registros:
            codigo = item.get(campo_codigo)
            descricao = item.get(campo_descricao, "")

            if codigo is None:
                continue

            conn.execute(f"""
                INSERT INTO {tabela}
                    (codigo, descricao, dados_json, atualizado_em)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(codigo) DO UPDATE SET
                    descricao = excluded.descricao,
                    dados_json = excluded.dados_json,
                    atualizado_em = excluded.atualizado_em
            """, (
                int(codigo),
                str(descricao or ""),
                json.dumps(item, ensure_ascii=False),
                data,
            ))


def salvar_residuos_api(registros, campo_codigo="resCodigoIbama", campo_descricao="resDescricao"):
    import json

    criar_tabelas_sincronizacao()
    data = agora()

    with conectar() as conn:
        for item in registros:
            codigo = item.get(campo_codigo)
            descricao = item.get(campo_descricao, "")

            if not codigo:
                continue

            conn.execute("""
                INSERT INTO sinir_residuos_api
                    (codigo_ibama, descricao, dados_json, atualizado_em)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(codigo_ibama) DO UPDATE SET
                    descricao = excluded.descricao,
                    dados_json = excluded.dados_json,
                    atualizado_em = excluded.atualizado_em
            """, (
                str(codigo),
                str(descricao or ""),
                json.dumps(item, ensure_ascii=False),
                data,
            ))


def contar_registros(tabela):
    criar_tabelas_sincronizacao()
    with conectar() as conn:
        row = conn.execute(f"SELECT COUNT(*) AS total FROM {tabela}").fetchone()
    return int(row["total"])

def listar_residuos_api(filtro="", limite=300):
    criar_tabelas_sincronizacao()

    filtro = str(filtro or "").strip()
    params = []

    sql = """
        SELECT codigo_ibama, descricao, dados_json, atualizado_em
        FROM sinir_residuos_api
        WHERE 1=1
    """

    if filtro:
        sql += " AND (codigo_ibama LIKE ? OR descricao LIKE ?)"
        params.extend([f"%{filtro}%", f"%{filtro}%"])

    sql += " ORDER BY codigo_ibama LIMIT ?"
    params.append(int(limite))

    with conectar() as conn:
        return [dict(row) for row in conn.execute(sql, params)]

def atualizar_catalogo_residuo(
    codigo_ibama,
    favorito=0,
    quantidade_padrao=0,
    uni_codigo=None,
    tie_codigo=None,
    cla_codigo=None,
    tia_codigo=None,
    tra_codigo=None,
    numero_onu="",
    classe_risco="",
    nome_embarque="",
    grupo_embalagem="",
):
    criar_tabelas_sincronizacao()

    with conectar() as conn:
        conn.execute("""
            INSERT OR IGNORE INTO residuos_sinir
                (codigo_ibama, criado_em, atualizado_em)
            VALUES (?, ?, ?)
        """, (codigo_ibama, agora(), agora()))

        conn.execute("""
            UPDATE residuos_sinir
            SET favorito = ?,
                quantidade_padrao = ?,
                uni_codigo = ?,
                tie_codigo = ?,
                cla_codigo = ?,
                tia_codigo = ?,
                tra_codigo = ?,
                numero_onu = ?,
                classe_risco = ?,
                nome_embarque = ?,
                grupo_embalagem = ?,
                ativo = 1,
                atualizado_em = ?
            WHERE codigo_ibama = ?
        """, (
            int(1 if favorito else 0),
            float(quantidade_padrao or 0),
            uni_codigo,
            tie_codigo,
            cla_codigo,
            tia_codigo,
            tra_codigo,
            numero_onu,
            classe_risco,
            nome_embarque,
            grupo_embalagem,
            agora(),
            codigo_ibama,
        ))