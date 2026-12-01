PREFIX = /usr/local

install:
	@echo "Instalando PlayerL..."
	mkdir -p $(PREFIX)/share/PlayerL
	cp player.py $(PREFIX)/share/PlayerL/
	cp style.css $(PREFIX)/share/PlayerL/
	mkdir -p /usr/share/applications
	cp PlayerL.desktop /usr/share/applications/
	update-desktop-database -q
	@echo "¡Instalación completada!"
	@echo ""
	@read -p "¿Deseas establecer PlayerL como el reproductor MP3 predeterminado del sistema? [s/N]: " respuesta; \
	if [ "$$respuesta" = "s" ] || [ "$$respuesta" = "S" ]; then \
		xdg-mime default PlayerL.desktop audio/mpeg audio/x-mp3; \
		echo "✔ PlayerL configurado como reproductor predeterminado para archivos MP3."; \
	else \
		echo "ℹ Operación omitida. Puedes cambiarlo más tarde desde las propiedades de archivos de Linux Mint."; \
	fi

uninstall:
	@echo "Desinstalando PlayerL..."
	rm -rf $(PREFIX)/share/PlayerL
	rm -f /usr/share/applications/PlayerL.desktop
	update-desktop-database -q
	@echo "¡Desinstalación completada!"