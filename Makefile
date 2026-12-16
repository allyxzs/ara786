.PHONY: build test demo grafico serve assets check clean

build:
	./bin/ara786 --version

test:
	python3 -m unittest discover -s tests -v

demo:
	./bin/ara786 demo

grafico:
	./bin/ara786 grafico assets/grafico.svg

serve:
	./bin/ara786 serve

assets:
	python3 tools/make_assets.py

check: test
	./bin/ara786 grafico /tmp/ara786-grafico-check.svg
	diff assets/grafico.svg /tmp/ara786-grafico-check.svg
	./bin/ara786 demo > /dev/null
	./bin/ara786 simular exemplo/cenario.json > /dev/null

clean:
	find . -name __pycache__ -type d -exec rm -rf {} +
