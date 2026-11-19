.PHONY: test-backend test-desktop test-qa

# Backend and Qt tests run in separate interpreter processes.
test-backend:
	python scripts/validate_offline.py --backend

test-desktop:
	@set +e; \
	QT_QPA_PLATFORM=offscreen PYTHONPATH=backend:desktop:. python -X faulthandler -m pytest -p no:randomly tests/desktop -m 'not integration' --ignore=tests/desktop/test_insights_chart_presentation.py -q --tb=short; first=$$?; \
	QT_QPA_PLATFORM=offscreen PYTHONPATH=backend:desktop:. python -X faulthandler -m pytest -p no:randomly tests/desktop/test_insights_chart_presentation.py -m 'not integration' -q --tb=short; second=$$?; \
	if [ $$first -ne 0 ] || [ $$second -ne 0 ]; then echo "Desktop tests failed (first=$$first, second=$$second); non-blocking by owner decision."; else echo "Desktop tests passed."; fi; exit 0

test-qa:
	python scripts/validate_offline.py --qa
