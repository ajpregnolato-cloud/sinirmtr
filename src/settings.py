from dataclasses import dataclass
from src.database import conectar, agora, normalizar_cnpj


@dataclass
class ApiSettings:
    base_url: str
    cpf_cnpj: str
    unidade: str
    senha: str


def carregar_configuracoes_api() -> ApiSettings:
    with conectar() as conn:
        row = conn.execute("""
            SELECT base_url, cpf_cnpj, unidade, senha
            FROM configuracoes_api
            WHERE id = 1
        """).fetchone()

    if not row:
        return ApiSettings(
            base_url="https://admin.sinir.gov.br/api",
            cpf_cnpj="",
            unidade="",
            senha="",
        )

    return ApiSettings(
        base_url=row["base_url"],
        cpf_cnpj=row["cpf_cnpj"],
        unidade=row["unidade"],
        senha=row["senha"],
    )


def salvar_configuracoes_api(base_url: str, cpf_cnpj: str, unidade: str, senha: str) -> None:
    with conectar() as conn:
        conn.execute("""
            UPDATE configuracoes_api
            SET base_url = ?,
                cpf_cnpj = ?,
                unidade = ?,
                senha = ?,
                atualizado_em = ?
            WHERE id = 1
        """, (
            base_url.strip().rstrip("/"),
            normalizar_cnpj(cpf_cnpj),
            str(unidade).strip(),
            senha.strip(),
            agora(),
        ))