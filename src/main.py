from fastapi import FastAPI

app = FastAPI()

@app.get("/")
async def read_root():
    return {"Hello": "World"}

@app.post("/feed")
async def read_feed(url: str):
    from src.services.Handler import Handler
    from src.domains.URL import URL

    safe_url = URL(url)
    feed = Handler.get_xml(safe_url)

    return {"feed": feed}
