.PHONY: env test catalog data-p0 prepare-eval prepare-opus wiki clean

env:
	bash scripts/setup_env.sh

test:
	PYTHONPATH=src .venv/bin/python -m pytest -q

catalog:
	.venv/bin/python scripts/catalog.py --markdown > data/manifests/DOWNLOADS.md
	.venv/bin/python scripts/catalog.py

data-p0:
	.venv/bin/python scripts/download_opus.py --priority P0 --keep-zip

prepare-eval:
	.venv/bin/python scripts/download_eval.py
	.venv/bin/python scripts/make_eval_set.py

prepare-opus:
	.venv/bin/python scripts/prepare_opus.py

wiki:
	mkdir -p data/raw/mono/bnwiki
	curl -L --fail --retry 5 -C - -o data/raw/mono/bnwiki/bnwiki-latest-pages-articles.xml.bz2 \
		https://dumps.wikimedia.org/bnwiki/latest/bnwiki-latest-pages-articles.xml.bz2

clean:
	find . -name '__pycache__' -type d -prune -exec rm -rf {} +
