"""Seed script — inserts demo account + sample applications.

Usage:
    cd backend && python -m scripts.seed
"""

import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import async_session_factory
from app.models.account import Account
from app.models.application import Application
from app.utils.crypto import encrypt_api_key

DEMO_ACCOUNT_ID = "a1b2c3d4e5f6"


async def seed() -> None:
    async with async_session_factory() as session:
        session: AsyncSession

        # Check if already seeded
        existing = await session.execute(
            select(Account).where(Account.ibm_cloud_account_id == DEMO_ACCOUNT_ID)
        )
        if existing.scalar_one_or_none():
            print("Seed data already exists — skipping.")
            return

        account = Account(
            name="Demo IBM Cloud Account",
            ibm_cloud_account_id=DEMO_ACCOUNT_ID,
            encrypted_api_key=encrypt_api_key("demo-api-key-not-real"),
        )
        session.add(account)
        await session.flush()

        apps = [
            Application(
                name="E-Commerce Platform",
                description="Primary customer-facing storefront and payment processing",
                tier="critical",
                source_region="us-south",
                target_region="us-east",
                account_id=account.id,
                confidence_score=85,
            ),
            Application(
                name="Internal Wiki",
                description="Employee knowledge base and documentation",
                tier="essential",
                source_region="us-south",
                target_region="eu-gb",
                account_id=account.id,
                confidence_score=45,
            ),
            Application(
                name="Payment Gateway",
                description="Real-time transaction processing service",
                tier="always_on",
                source_region="us-south",
                target_region="us-east",
                account_id=account.id,
                confidence_score=92,
            ),
        ]
        session.add_all(apps)
        await session.commit()
        print(f"Seeded 1 account and {len(apps)} applications.")


if __name__ == "__main__":
    asyncio.run(seed())
