# Casio · Pocket Link Rev. B

[Pocket Link](../README.md) · [English](#english)

**Position 3** · Utiliser J5 ou J6, jamais les deux à la fois. Seul le VX-4 a été vérifié en émission et en réception sur les deux prises de la Rev. B. Les autres profils sont des compatibilités théoriques fondées sur les interfaces et commandes documentées.

| Modèles · Models | J5 · 30 broches / 30-pin | J6 · 2,5 mm TRS | Commandes · Commands |
|---|---|---|---|
| VX-4 | ✓ | ✓ | F.COM |
| VX-3, FX-870P | ◇ | ◇ | F.COM |
| FX-890P, Z-1, Z-1GR, Z-1GRA | ◇ | ◇ | F.COM |
| VX-1, VX-2, FX-840P, FX-841P | ◇ | — | COM0 |
| FX-850P, FX-860P, FX-860Pvc, FX-880P | ◇ | — | COM0 |

✓ vérifié / verified · ◇ à confirmer / provisional · — non proposé / no profile

## Français

Commencer avec **2 400 bauds, 8E1**, une zone BASIC libre et l’exemple fourni. Utiliser uniquement des listings ASCII numérotés. La transmission emploie XON/XOFF, CR LF et la fin de fichier 1A.

- **F.COM** · Sur VX-4, faire SHIFT → CASL, puis D et R pour RS232C, D et S pour Switch. Mettre Busy et End sur ON, CTS, DSR, CD et SI/SO sur OFF. Choisir une zone P libre puis L pour charger ou S pour sauvegarder. L’accès à F.COM varie selon le modèle.
- **COM0** · Sur le Casio, entrer `LOAD "COM0:5,E,8,1,N,N,N,B,N"` puis envoyer depuis Pocket Link. Pour le retour, cliquer sur **Recevoir**, puis saisir `SAVE "COM0:5,E,8,1,N,N,N,B,N"`. Le logiciel adapte le premier chiffre au débit sélectionné.

Le profil **ASCII 8E1** est réservé aux machines dont le brochage et le protocole ont été vérifiés. Une prise 2,5 mm seule ne suffit pas à établir la compatibilité. Le FX-603P utilise un autre langage de programmation. Les programmes binaires, les caractères propriétaires et les protocoles des calculatrices graphiques ne sont pas pris en charge.

## English

**Switch 3** · Use J5 or J6, never both. Only the VX-4 has been verified in both directions on both Rev. B connectors. The other profiles are provisional, based on documented hardware and commands.

Start with **2400 baud, 8E1**, an empty BASIC slot and the included example. Use numbered ASCII listings only. Transfers use XON/XOFF, CR LF and a final 1A byte.

- **F.COM** · On VX-4, use SHIFT → CASL, D then R for RS232C and D then S for Switch. Set Busy and End ON, CTS, DSR, CD and SI/SO OFF. Select an empty P slot, then L to load or S to save. The F.COM shortcut varies by model.
- **COM0** · Enter `LOAD "COM0:5,E,8,1,N,N,N,B,N"` on the Casio, then send from Pocket Link. To transfer back, click **Receive**, then enter `SAVE "COM0:5,E,8,1,N,N,N,B,N"`. Pocket Link adjusts the first digit to match the selected speed.

Use **ASCII 8E1** only after checking the pinout and protocol. A 2.5 mm socket alone does not establish compatibility. The FX-603P uses another programming language. Binary programs, custom character sets and graphing calculator protocols are outside these profiles.

## Références · References

- [Takamatsu · 30-pin and TRS cables](https://tmfg.jp/products/list?category_id=19) · [2.5 mm cable](https://tmfg.jp/products/detail/86)
- [Centre for Computing History · FA-6](https://www.computinghistory.org.uk/det/36793/Casio-FA-6/) · [Mani · FX-850P/880P USB interface](https://manib.bplaced.net/blog/usb-interface/usb-interface/)
- [Casio FX-850P/880P](https://casio.ledudu.com/images/pockets/casio/manuels/fx850pfx880p.pdf#page=96) · [COM0](https://www.geocities.ws/mundocasio/880/trucos/documentos.htm) · [Casio FX-890P/Z-1/Z-1GR](https://casio.ledudu.com/images/pockets/casio/manuels/FX890PZ1Z1GR_eng.pdf#page=80)
