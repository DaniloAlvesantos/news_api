import asyncio

from sqlalchemy.dialects.postgresql import insert

from .models import AssetORM, SourceORM
from .session import AsyncSessionLocal, close_resources

SEED_SOURCES = [
    {
        "name": "NeoFeed",
        "url": "https://neofeed.com.br/feed/",
        "kind": "rss",
        "enabled": True,
    },
    {
        "name": "InfoMoney",
        "url": "https://www.infomoney.com.br/feed/",
        "kind": "rss",
        "enabled": True,
    },
    {
        "name": "Money Times",
        "url": "https://www.moneytimes.com.br/feed/",
        "kind": "rss",
        "enabled": True,
    },
]

SEED_ASSETS = [
    {"ticker": "PETR4", "company_name": "Petrobras PN", "aliases": ["Petrobras", "Petróleo Brasileiro", "PETR3", "PETR4"], "sector": "Oil & Gas"},
    {"ticker": "PETR3", "company_name": "Petrobras ON", "aliases": ["Petrobras", "Petróleo Brasileiro", "PETR3"], "sector": "Oil & Gas"},
    {"ticker": "VALE3", "company_name": "Vale", "aliases": ["Vale", "Vale S.A.", "VALE3"], "sector": "Mining"},
    {"ticker": "ITUB4", "company_name": "Itaú Unibanco", "aliases": ["Itaú", "Itau", "Itaú Unibanco", "ITUB4", "ITUB3"], "sector": "Financials"},
    {"ticker": "BBDC4", "company_name": "Bradesco", "aliases": ["Bradesco", "Banco Bradesco", "BBDC4", "BBDC3"], "sector": "Financials"},
    {"ticker": "BBAS3", "company_name": "Banco do Brasil", "aliases": ["Banco do Brasil", "BB", "BBAS3"], "sector": "Financials"},
    {"ticker": "BPAC11", "company_name": "BTG Pactual", "aliases": ["BTG", "BTG Pactual", "BPAC11"], "sector": "Financials"},
    {"ticker": "B3SA3", "company_name": "B3", "aliases": ["B3", "Brasil Bolsa Balcão", "B3SA3"], "sector": "Financials"},
    {"ticker": "WEGE3", "company_name": "WEG", "aliases": ["WEG", "WEGE3"], "sector": "Industrials"},
    {"ticker": "ABEV3", "company_name": "Ambev", "aliases": ["Ambev", "ABEV3"], "sector": "Consumer Staples"},
    {"ticker": "SUZB3", "company_name": "Suzano", "aliases": ["Suzano", "SUZB3"], "sector": "Materials"},
    {"ticker": "GGBR4", "company_name": "Gerdau", "aliases": ["Gerdau", "GGBR4"], "sector": "Materials"},
    {"ticker": "RENT3", "company_name": "Localiza", "aliases": ["Localiza", "Localiza&Co", "RENT3"], "sector": "Consumer Discretionary"},
    {"ticker": "ELET3", "company_name": "Eletrobras", "aliases": ["Eletrobras", "Axia", "ELET3", "ELET6"], "sector": "Utilities"},
    {"ticker": "EQTL3", "company_name": "Equatorial Energia", "aliases": ["Equatorial", "EQTL3"], "sector": "Utilities"},
    {"ticker": "PRIO3", "company_name": "PRIO", "aliases": ["PRIO", "PetroRio", "PRIO3"], "sector": "Oil & Gas"},
    {"ticker": "CSAN3", "company_name": "Cosan", "aliases": ["Cosan", "CSAN3"], "sector": "Energy"},
    {"ticker": "JBSS3", "company_name": "JBS", "aliases": ["JBS", "JBSS3"], "sector": "Consumer Staples"},
    {"ticker": "EMBR3", "company_name": "Embraer", "aliases": ["Embraer", "EMBR3"], "sector": "Aerospace & Defense"},
    {"ticker": "MGLU3", "company_name": "Magazine Luiza", "aliases": ["Magalu", "Magazine Luiza", "MGLU3"], "sector": "Retail"},
    {"ticker": "LREN3", "company_name": "Lojas Renner", "aliases": ["Renner", "Lojas Renner", "LREN3"], "sector": "Retail"},
    {"ticker": "RADL3", "company_name": "Raia Drogasil", "aliases": ["Raia Drogasil", "RD Saúde", "RADL3"], "sector": "Healthcare"},
    {"ticker": "HAPV3", "company_name": "Hapvida", "aliases": ["Hapvida", "HAPV3"], "sector": "Healthcare"},
    {"ticker": "VIVT3", "company_name": "Telefônica Brasil", "aliases": ["Vivo", "Telefônica Brasil", "VIVT3"], "sector": "Telecom"},
    {"ticker": "TOTS3", "company_name": "TOTVS", "aliases": ["TOTVS", "Totvs", "TOTS3"], "sector": "Technology"},
]


async def seed_database() -> tuple[int, int]:
    async with AsyncSessionLocal() as session:
        src_stmt = (
            insert(SourceORM)
            .values(SEED_SOURCES)
            .on_conflict_do_nothing(index_elements=["url"])
            .returning(SourceORM.id)
        )
        src_result = await session.execute(src_stmt)
        inserted_sources = len(src_result.all())

        asset_stmt = (
            insert(AssetORM)
            .values(SEED_ASSETS)
            .on_conflict_do_nothing(index_elements=["ticker"])
            .returning(AssetORM.ticker)
        )
        asset_result = await session.execute(asset_stmt)
        inserted_assets = len(asset_result.all())

        await session.commit()
    return inserted_sources, inserted_assets


async def main() -> None:
    try:
        inserted_sources, inserted_assets = await seed_database()
        print(
            f"Seed complete: {inserted_sources} sources inserted, {inserted_assets} B3 assets inserted."
        )
    finally:
        await close_resources()


if __name__ == "__main__":
    asyncio.run(main())
