IMAGE := usb-dock-cad
VIEWER := usb-dock-cad-viewer
USER_IDS := --user "$$(id -u):$$(id -g)"
PROJECT := type=bind,src=$(CURDIR),dst=/work
RUN := docker run --rm $(USER_IDS) --mount "$(PROJECT)" $(IMAGE)

.PHONY: image export test viewer viewer-stop
image:
	docker build --target cad -t $(IMAGE) .

export:
	$(RUN)

test:
	$(RUN) python -m unittest -v

viewer:
	docker build --target viewer -t $(VIEWER) .
	docker run --detach --rm --init --stop-signal SIGINT --name $(VIEWER) $(USER_IDS) \
		--publish 127.0.0.1:3939:3939 --mount "$(PROJECT),readonly" $(VIEWER) python -u live_view.py
	@printf 'Open http://127.0.0.1:3939 in Chrome.\n'

viewer-stop:
	docker stop $(VIEWER)
