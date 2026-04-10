import asyncio

from dotenv import load_dotenv


async def main():
    load_dotenv()
    from src.telegram.bot import start_bot
    await start_bot()


if __name__ == "__main__":
    asyncio.run(main())
