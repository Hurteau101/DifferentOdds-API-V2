import asyncio
import os
import urllib
from urllib.parse import urlencode
from Books.Bases.auth_base import AuthBase
from LoggingHelper.logging_helper import insert_log, ErrorTypes
from curl_cffi import AsyncSession as CurlAsyncSession
import json
import asyncio

class FanduelAuth(AuthBase):
    def __init__(self):
        super().__init__(book_name="fanduel", category="sgp", precalculated_additional_time=60)
        self.basic_auth = os.getenv("COMMON_FLIFF_BASIC_AUTH_TOKEN")


    async def run_auth(self) -> bool:
        async with CurlAsyncSession(impersonate=self.impersonate) as session:
            email = os.getenv("FANDUEL_EMAIL")
            password = os.getenv("FANDUEL_PASSWORD")
            fanduel_auth = os.getenv("FANDUEL_BASIC_AUTH")

            if fanduel_auth is None:
                raise ValueError("Fanduel auth not set")

            if email is None or password is None:
                raise ValueError("Fanduel Password or Email not set")

            api_data = await self.api_caller(
                session=session,
                url="https://api.fanduel.ca/sessions",
                method="POST",
                default_headers=False,
                valid_codes=[201, 200],
                headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:161.0) Gecko/20100101 Firefox/161.0',
                    'Accept': 'application/vnd.fanduel.reduced_user_view+json',
                    'Accept-Language': 'en-US',
                    'Accept-Encoding': 'gzip, deflate, br, zstd',
                    'Content-Type': 'application/json;charset=utf-8',
                    'Authorization': f'Basic {fanduel_auth}',
                    'X-Product-Region': 'AB',
                    'X-Installation-id': 'e73db327-c221-4ae4-bc33-afa4ad0fbf04',
                    'X-Brand': 'FANDUEL',
                    'X-Geo-Region': '',
                    'x-px-context': '_px3=a139cda896206844093bf650070bc3ce85629012dd09a0f4ca280f32b6cd2f69:coIXeFKVYIqc2gXZxcbEl3GkDXv4nSA6VxUl1ra2IOAOsR57h7Pa+jnqEI117qiBzel4+HeAhuE4sP+kp6c0hA==:1000:oratpWY3MwLzRP/CrVzdG9Pmnl2Vrc/nyLyw+GkOUoW5MAXriUnlKVwL9pMnFtIqOqzM9ebNPY/bEzhTwg2ntnvfsNsf3HKLtGHAZDoWKClbLjCEzfXtU+V3dYQxr5iPYar0qgsExwZgNWObD9LLE4DiayWqBqa3TotackP/xnwz8DLQ7moelNdOPJ/hgNBTgXNbx/b1jjSO780hsn7kjig96qnf1vce2YmFH3UWQM4Cwx8Y6RjCGsN04Neo3Dd7mHCd1XitNUVtJwBn2JpcPZxs3h+98d0owqKHrk6m6dn91sLCBf6bVkFnpshfzm25BDS1xHp2wq10wNOlcPmuiBL0M1mOpjTb9IaDlHpcATNHtTFL32ZWEvT+6UiwlsYnmmbnZb1q0EBbLJpCjpYtIP/DDmFEsD2EiWRkVRFz6cll7rd6GC2tL830n9XhTwZYP4u/BVib7fYcc93byLfmeQ==;_pxvid=0a29fc40-efac-11f1-b243-6284cfc59c2d;pxcts=0a2a0288-efac-11f1-b243-ca356dbd67b9;',
                    'Origin': 'https://account.ab.sportsbook.fanduel.ca',
                    'Connection': 'keep-alive',
                    'Referer': 'https://account.ab.sportsbook.fanduel.ca/',
                    'Sec-Fetch-Dest': 'empty',
                    'Sec-Fetch-Mode': 'cors',
                    'Sec-Fetch-Site': 'same-site',
                    'TE': 'trailers'
                },
                data=json.dumps({
                    "email": email,
                    "password": password,
                    "product": "SB",
                    "location": "AB",
                    "login_method": "EMAIL_PASSWORD"
                })
            )

            session = api_data.get("sessions", []) or []

            if not api_data or not session:
                insert_log(
                    book_name=self.book_data.title,
                    error_type=ErrorTypes.AUTH,
                    error_message="Could not get auth token"
                )
                return False

            login_auth = next((
                sess.get("id")
                for sess in session
            ), None)

            if not login_auth:
                insert_log(
                    book_name=self.book_data.title,
                    error_type=ErrorTypes.AUTH,
                    error_message="No session ID found"
                )
                return False

            await self.store_data(
                key_name=self.auth_id_name,
                data_to_store=login_auth,
                expiration_time=self.pre_calculated_redis_expiration
            )

            return True


if __name__ == "__main__":
    fanduel = FanduelAuth()
    asyncio.run(fanduel.run_auth())

