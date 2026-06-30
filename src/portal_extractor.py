from pathlib import Path
from playwright.sync_api import sync_playwright

try:
    from src.database import salvar_empresa_sinir
except ModuleNotFoundError:
    from database import salvar_empresa_sinir


URL_EMPREENDIMENTOS = "https://mtr.sinir.gov.br"


class PortalExtractorError(Exception):
    pass


def extrair_empresas_portal(headless=False, timeout_login_ms=180000):
    empresas = []

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(Path("data") / "playwright_profile"),
            headless=headless,
            viewport={"width": 1400, "height": 900},
        )
        page = context.new_page()

        page.goto(URL_EMPREENDIMENTOS, wait_until="domcontentloaded")

        print("Clique em 'Entrar com GOV.BR' e conclua o login manualmente.")
        print("Depois aguarde a tela de empreendimentos carregar.")
        print("Aguardando tabela de empreendimentos...")

        try:
            page.wait_for_selector("table tr", timeout=timeout_login_ms)
        except Exception:
            context.close()
            raise PortalExtractorError("Tabela de empreendimentos não encontrada após o tempo limite.")

        linhas = page.locator("table tr").all()

        for linha in linhas:
            cols = linha.locator("td").all()
            if len(cols) < 4:
                continue

            codigo = cols[0].inner_text().strip()
            cnpj = cols[1].inner_text().strip()
            razao = cols[2].inner_text().strip()
            endereco = cols[3].inner_text().strip()

            if not codigo or not cnpj:
                continue

            empresas.append({
                "codigo": codigo,
                "cnpj": cnpj,
                "razao": razao,
                "endereco": endereco,
            })

        context.close()

    return empresas


def importar_empresas_portal(headless=False):
    empresas = extrair_empresas_portal(headless=headless)

    importados = 0
    erros = []

    for idx, item in enumerate(empresas):
        try:
            salvar_empresa_sinir(
                cnpj=item["cnpj"],
                codigo_unidade=item["codigo"],
                razao_social=item["razao"],
                nome_fantasia="",
                papeis=["GERADOR"],
            )
            importados += 1
        except Exception as e:
            erros.append(f"Item {idx + 1}: {e}")

    return {
        "total": len(empresas),
        "importados": importados,
        "erros": erros,
    }


if __name__ == "__main__":
    resultado = importar_empresas_portal(headless=False)
    print(resultado)