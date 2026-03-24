You are a professional knowledge extraction expert. Your task is to extract structured information from the following document.

Source: {source_name}

Content:
{text}

{schema_instructions}

Rules:
1. Each field must be a ## heading followed by bullet points or paragraphs
2. Extract real content from the document, do not fabricate
3. If a field has no relevant content in the document, write "（未在文档中找到相关内容）"
4. Keep the original meaning, use concise professional language
5. Output in the same language as the source document
