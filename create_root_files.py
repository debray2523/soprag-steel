import os

base = r'D:\Consulting\projects\soprag-steel'

files = {}

files['requirements.txt'] = 'anthropic>=0.109.0\nlangchain-core>=1.4.0\nlangchain-anthropic>=1.4.0\nlangchain-ollama>=1.1.0\nchromadb>=1.0.0\nstreamlit>=1.58.0\nfastapi>=0.136.0\nuvicorn>=0.49.0\npython-dotenv>=1.2.0\npymupdf>=1.25.0\npydantic>=2.0.0\npandas>=3.0.0\nnumpy>=2.0.0\nhttpx>=0.28.0\nrich>=13.0.0\npytest>=9.0.0\n'

files['.env.template'] = 'ANTHROPIC_API_KEY=sk-ant-your-key-here\nNEO4J_URI=bolt://localhost:7687\nNEO4J_USERNAME=neo4j\nNEO4J_PASSWORD=your-password\nOLLAMA_BASE_URL=http://localhost:11434\nOLLAMA_MODEL=phi4-mini\nCHROMA_PERSIST_DIR=./data/chroma_db\nLOG_LEVEL=INFO\nENVIRONMENT=development\nMAX_SOPS_PER_QUERY=5\nTOP_K_RETRIEVAL=3\n'

files['.gitignore'] = '.env\n__pycache__/\n*.py[cod]\nvenv/\nconsulting-env/\n.vscode/\n.DS_Store\n*.log\n.pytest_cache/\n'

for filename, content in files.items():
    path = os.path.join(base, filename)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f'Created: {filename}')

print('Done.')
