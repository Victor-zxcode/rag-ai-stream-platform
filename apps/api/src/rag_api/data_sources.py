from uuid import NAMESPACE_URL, uuid5

CDC_TENANT_ID = "system_default"
CDC_USER_ID = "system"
CDC_FILENAME = "cdc.txt"
CDC_DOCUMENT_ID = uuid5(NAMESPACE_URL, "rag-ai-first:legislation:cdc:v1")
