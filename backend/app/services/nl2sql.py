"""Natural Language to SQL conversion service using OpenAI."""

from openai import AsyncOpenAI
from app.config import settings
from app.models.database import DatabaseType
import logging
import httpx
import json

logger = logging.getLogger(__name__)


class NaturalLanguageToSQLService:
    """Service for converting natural language queries to SQL using OpenAI."""

    def __init__(self):
        """Initialize OpenAI client."""
        client_kwargs = {"api_key": settings.openai_api_key}
        if settings.openai_api_base:
            client_kwargs["base_url"] = settings.openai_api_base
        self.client = AsyncOpenAI(**client_kwargs)
        self.model = settings.openai_model

    def _build_prompt(
        self, user_prompt: str, metadata: dict, db_type: DatabaseType = DatabaseType.POSTGRESQL
    ) -> list[dict[str, str]]:
        """Build the prompt for OpenAI with database metadata context.

        Args:
            user_prompt: Natural language query from user
            metadata: Database schema metadata dictionary
            db_type: Database type (PostgreSQL or MySQL)

        Returns:
            List of messages for OpenAI chat completion
        """
        # Build schema context
        schema_context = []
        for table in metadata.get("tables", []):
            columns_info = []
            for col in table.get("columns", []):
                col_desc = f"  - {col['name']} ({col['dataType']})"
                if col.get("primaryKey"):
                    col_desc += " PRIMARY KEY"
                if not col.get("nullable", True):
                    col_desc += " NOT NULL"
                if col.get("unique"):
                    col_desc += " UNIQUE"
                columns_info.append(col_desc)

            row_count = table.get("rowCount", "unknown")
            table_info = f"Table: {table['schemaName']}.{table['name']} ({row_count} rows)\n"
            table_info += "\n".join(columns_info)
            schema_context.append(table_info)

        for view in metadata.get("views", []):
            columns_info = [f"  - {col['name']} ({col['dataType']})" for col in view.get("columns", [])]
            view_info = f"View: {view['schemaName']}.{view['name']}\n"
            view_info += "\n".join(columns_info)
            schema_context.append(view_info)

        schema_text = "\n\n".join(schema_context)

        # Build database-specific rules
        if db_type == DatabaseType.MYSQL:
            db_name = "MySQL"
            syntax_rules = """3. Use backticks for identifiers (e.g., `table_name`, `column_name`)
4. Return valid MySQL syntax
5. Use MySQL LIMIT syntax (LIMIT n)
6. Be aware of MySQL-specific features like AUTO_INCREMENT"""
        else:
            db_name = "PostgreSQL"
            syntax_rules = """3. Use proper schema qualification (schema.table)
4. Return valid PostgreSQL syntax
5. Use double quotes for identifiers if needed"""

        system_message = f"""You are an expert SQL query generator for {db_name} databases.

Database Schema:
{schema_text}

Rules:
1. Generate ONLY SELECT queries (no INSERT/UPDATE/DELETE/DROP)
2. Always include LIMIT clause (max 1000 rows)
{syntax_rules}
7. Handle both English and Chinese natural language
8. Be concise - return just the SQL query

Output format:
Return ONLY the SQL query, nothing else. No explanations, no markdown, just the SQL."""

        return [
            {"role": "system", "content": system_message},
            {"role": "user", "content": user_prompt},
        ]

    async def generate_sql(
        self, user_prompt: str, metadata: dict, db_type: DatabaseType = DatabaseType.POSTGRESQL
    ) -> dict[str, str]:
        """Convert natural language to SQL query.

        Args:
            user_prompt: Natural language query
            metadata: Database schema metadata dictionary
            db_type: Database type (PostgreSQL or MySQL)

        Returns:
            Dict with 'sql' and 'explanation' keys

        Raises:
            Exception: If API call fails
        """
        try:
            messages = self._build_prompt(user_prompt, metadata, db_type)

            # If using a proxy, use direct HTTP request to handle non-standard responses
            if settings.openai_api_base:
                async with httpx.AsyncClient(timeout=60.0) as http_client:
                    api_url = settings.openai_api_base.rstrip("/")
                    # Try different endpoints - /v1/chat/completions first (standard for New API gateway)
                    for endpoint in ["/v1/chat/completions", "/chat/completions", "/v1/completions"]:
                        url = f"{api_url}{endpoint}"
                        logger.info(f"Trying API URL: {url}")
                        response = await http_client.post(
                            url,
                            json={
                                "model": settings.openai_model,
                                "messages": messages,
                                "temperature": 0.1,
                                "max_tokens": 500,
                            },
                            headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                        )
                        logger.info(f"Response Status: {response.status_code}, Content-Type: {response.headers.get('content-type', 'N/A')}")
                        logger.info(f"Response Body (first 300 chars): {response.text[:300]}")

                        # If we got a valid JSON response, use it
                        if response.status_code == 200:
                            content_type = response.headers.get("content-type", "")
                            if "json" in content_type:
                                break

                    if response.status_code != 200 or "json" not in response.headers.get("content-type", ""):
                        raise Exception(f"API request failed. Status: {response.status_code}, Response: {response.text[:300]}")

                    # Try to parse as JSON first
                    try:
                        raw_data = response.json()
                    except json.JSONDecodeError:
                        # If not JSON, treat the entire response as the generated SQL
                        generated_sql = response.text.strip()
                        logger.info(f"Response was plain text, using as SQL directly")
                        pass
                    else:
                        # Successfully parsed JSON
                        logger.info(f"API response type: {type(raw_data)}, keys: {raw_data.keys() if isinstance(raw_data, dict) else 'N/A'}")

                        # Handle different response formats
                        if isinstance(raw_data, dict):
                            # Standard OpenAI format
                            if "choices" in raw_data:
                                msg_content = raw_data["choices"][0]["message"].get("content")
                                generated_sql = msg_content if msg_content else ""
                            # Some proxies return the content directly
                            elif "content" in raw_data:
                                generated_sql = str(raw_data["content"] or "")
                            # Some proxies return "result" or "text"
                            elif "result" in raw_data:
                                generated_sql = str(raw_data["result"] or "")
                            elif "text" in raw_data:
                                generated_sql = str(raw_data["text"] or "")
                            else:
                                generated_sql = json.dumps(raw_data, ensure_ascii=False)
                        elif isinstance(raw_data, str):
                            generated_sql = raw_data.strip()
                        else:
                            generated_sql = str(raw_data).strip()

                        generated_sql = generated_sql.strip()

            else:
                # Standard OpenAI API call
                response = await self.client.chat.completions.create(
                    model=settings.openai_model,
                    messages=messages,
                    temperature=0.1,
                    max_tokens=500,
                )
                msg_content = response.choices[0].message.content
                generated_sql = msg_content if msg_content else ""

            # Clean up the response (remove markdown code blocks if present)
            if generated_sql.startswith("```sql"):
                generated_sql = generated_sql.replace("```sql", "").replace("```", "").strip()
            elif generated_sql.startswith("```"):
                generated_sql = generated_sql.replace("```", "").strip()

            # Generate explanation
            explanation = f"Generated SQL from: {user_prompt}"

            logger.info(f"Generated SQL for prompt: {user_prompt[:50]}...")
            logger.info(f"Generated SQL: {generated_sql[:100]}...")

            return {"sql": generated_sql, "explanation": explanation}

        except Exception as e:
            logger.error(f"Failed to generate SQL: {str(e)}")
            raise Exception(f"Failed to generate SQL: {str(e)}")


# Global instance
nl2sql_service = NaturalLanguageToSQLService()
