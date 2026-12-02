.PHONY: setup build test grc grc-frontend offline-iq replay clean

setup:
	bash environment/setup.sh

build: setup
	bash scripts/build_generated.sh

test:
	bash scripts/test.sh

grc:
	bash scripts/run_grc.sh

grc-frontend:
	bash scripts/run_grc.sh src/grc/frontend_detector.grc

offline-iq:
	bash scripts/generate_test_iq.sh --output data/iq/example.fc32 --duration 0.15

replay:
	bash scripts/run_rx.sh --iq data/iq/example.fc32 --pcap off --duration 3

clean:
	rm -rf build
	rm -f src/python/cdig80211/generated/wifi_phy_hier.py src/python/cdig80211/generated/wifi_phy_hier.block.yml
