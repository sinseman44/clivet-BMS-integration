# clivet-BMS-integration

[English](README.md)

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg?style=for-the-badge)](https://github.com/hacs/integration)
[![License](https://img.shields.io/github/license/sinseman44/clivet-BMS-Integration?style=for-the-badge)](https://github.com/sinseman44/clivet-BMS-Integration/blob/main/LICENSE)
[![Latest Release](https://img.shields.io/github/v/release/sinseman44/clivet-BMS-Integration?style=for-the-badge)](https://github.com/sinseman44/clivet-BMS-Integration/releases)
<br />

![intro](png/water_heater.png)

_Avertissement : cette intégration n'est pas une intégration officielle Clivet. Utilisez-la à vos risques et périls._

**clivet-BMS-Integration** est une intégration Home Assistant pour chauffe-eau thermodynamique Clivet via BMS (Building Management System) et protocole Modbus RTU (RS485) ou TCP.

## Building Management System (BMS)

Avec un BMS, les propriétaires peuvent surveiller et gérer des systèmes comme la climatisation, le chauffage, la ventilation, l'éclairage ou l'alimentation en énergie.
Les objectifs de l'automatisation du bâtiment sont notamment l'amélioration du confort, l'exploitation efficace des équipements, la réduction de la consommation d'énergie, la baisse des coûts de maintenance et l'amélioration de la sécurité.

La plupart des réseaux d'automatisation du bâtiment reposent sur un bus primaire et un bus secondaire qui relient des contrôleurs de haut niveau à des contrôleurs de bas niveau, des entrées/sorties et une interface utilisateur.
Historiquement, la connectivité physique entre les appareils était assurée par fibre optique dédiée, Ethernet, ARCNET, RS-232, **RS-485** ou par des réseaux sans fil spécialisés à faible débit.

## Modbus RTU

**Modbus** est un protocole de communication client/serveur de la couche application du modèle OSI. Il a été développé pour les applications industrielles, reste relativement simple à déployer et à maintenir, et impose peu de contraintes sur le format des données transmises.

Les supports courants pour la communication Modbus sont :
* TCP/IP sur Ethernet
* Communication série asynchrone : EIA/TIA-232-E, EIA-422, EIA/TIA-485-A, fibre, radiofréquence
* Modbus PLUS, réseau haut débit à passage de jeton

Le standard Modbus définit MODBUS over Serial Line, un protocole de couche liaison permettant au protocole applicatif Modbus de communiquer sur un bus série. Modbus Serial Line est un protocole maître/esclave qui prend en charge un maître et plusieurs esclaves sur le bus série.
Un bus série Modbus peut contenir jusqu'à 247 esclaves communiquant avec un maître. Chaque esclave doit avoir une adresse unique de 1 à 247.
Modbus over Serial Line possède deux modes de transmission : RTU et ASCII.

Modbus RTU (Remote Terminal Unit) utilise une représentation binaire compacte des données. Le format RTU ajoute un contrôle CRC afin de vérifier la fiabilité des échanges.

## Modbus TCP

Modbus TCP/IP, aussi appelé Modbus-TCP, est simplement le protocole Modbus RTU transporté sur une interface TCP fonctionnant sur Ethernet.
Modbus TCP/IP utilise TCP/IP et Ethernet pour transporter la structure des messages Modbus entre équipements compatibles. Le message Modbus est encapsulé dans une trame TCP/IP Ethernet.

# Support

<a href="https://www.buymeacoffee.com/sinseman44" target="_blank"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me A Coffee" style="height: 40px !important;width: 145px !important;" ></a>

# Todo 📃 et rapports de bugs 🐞

Voir la [liste GitHub des tâches et bugs](https://github.com/sinseman44/clivet-BMS-Integration/issues)

# Démarrage

## Architecture

Deux architectures sont possibles : une architecture filaire où le système Clivet est connecté au serveur Home Assistant via un dongle USB/RS485, et une architecture sans fil où le système Clivet est connecté à un appareil RS485/Wi-Fi présent sur le même réseau Wi-Fi que le serveur Home Assistant.

![Architecture](png/modbus_architecture.png)

En terminologie IEEE 802.11 (Wi-Fi), une station (STA) est un appareil capable d'utiliser le protocole 802.11. Il peut s'agir d'un ordinateur portable, d'un ordinateur de bureau, d'un PDA, d'un point d'accès ou d'un téléphone Wi-Fi. Une STA peut être fixe, mobile ou portable.

## Prérequis

* Une installation Home Assistant avec un port USB libre pour les systèmes filaires.
* Un dongle USB RS485 (exemple : DSD Tech SH-U11) pour les systèmes filaires, ou un appareil RS485/Wi-Fi (exemple : Elfin EW11A ou Elfin EW11-0, [exemple de configuration](EW11-config.md)) pour les systèmes sans fil.
* Un chauffe-eau Clivet.
* La communication Modbus activée.
* Un connecteur __XHB2.54-3Y__ pour le connecteur Modbus de la carte mère Clivet.
* Une résistance de terminaison Modbus de __120 Ohm__.

![connector](png/XHB2_54-3Y.png)

## Raccordement

### Avec la carte principale Clivet et un dongle USB RS485

![Schematic1](png/schematics_wire.png)

* Connecteur CN26 Modbus Y vers dongle USB A+
* Connecteur CN26 Modbus X vers dongle USB B-
* Connecteur CN26 Modbus E vers dongle USB GND

> [!NOTE]
> Une résistance de 120 Ohm entre A+ et B- est essentielle au bon fonctionnement d'une ligne série RS485 Modbus. Elle permet de terminer la ligne et d'assurer une bonne communication, même avec de grandes longueurs de câble.

### Avec la carte principale Clivet et un appareil RS485/Wi-Fi

![Schematic2](png/schematics_wireless.png)

* Connecteur CN26 Modbus Y vers appareil RS485/Wi-Fi A+
* Connecteur CN26 Modbus X vers appareil RS485/Wi-Fi B-
* Connecteur CN26 Modbus E vers appareil RS485/Wi-Fi GND

> [!NOTE]
> Une résistance de 120 Ohm entre A+ et B- est essentielle au bon fonctionnement d'une ligne série RS485 Modbus. Elle permet de terminer la ligne et d'assurer une bonne communication, même avec de grandes longueurs de câble.

## Installation

Installation via HACS : dans HACS, cliquez sur les trois points en haut à droite, choisissez l'ajout d'un dépôt personnalisé et ajoutez https://github.com/sinseman44/clivet-BMS-Integration à la liste.<br />
Installation manuelle : clonez ou copiez ce dépôt, puis copiez le dossier `custom_components/clivet_bms` dans `/custom_components/clivet_bms`.<br />

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=sinseman44&repository=clivet-BMS-Integration&category=integration)
[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=clivet_bms)

## Reconnaissance du dongle RS485/USB dans Home Assistant

Après avoir branché le dongle USB, vérifiez qu'il est reconnu par Home Assistant parmi les périphériques `tty`.<br />
Exemple : `ttyUSB0` est le noeud ajouté pour l'appareil. Son chemin absolu, par exemple `/dev/ttyUSB0`, sera utilisé dans la configuration du composant.<br />

![HA_hardware](png/HA_hardware_tty.png)

## Installation Clivet BMS

La première page après l'installation du composant permet de choisir le mode de communication Modbus.
* Modbus TCP pour un système sans fil
* Modbus RTU pour un système filaire

![HA_choice](png/config_comm.png)

Selon le choix effectué, l'étape suivante est la configuration Modbus RTU ou Modbus TCP.<br />

## Installation Clivet RTU

Tous les champs série sont préremplis avec les valeurs par défaut définies par Clivet.<br />
Adaptez les champs à votre configuration.<br />
L'intervalle de mise à jour contrôle la fréquence à laquelle Home Assistant interroge les registres Modbus. La valeur par défaut est 30 secondes.

![HA_rtu_config](png/config_rtu.png)

> [!NOTE]
> Chaque unité de contrôle possède une adresse spécifique, 1 par défaut. Les adresses possibles vont de 1 à 247.

## Installation Clivet TCP

Tous les champs sont préremplis avec des valeurs par défaut.<br />
Adaptez les champs à votre configuration.<br />
L'intervalle de mise à jour contrôle la fréquence à laquelle Home Assistant interroge les registres Modbus. La valeur par défaut est 30 secondes.

![HA_tcp_config](png/config_tcp.png)

## Options

Après configuration de l'intégration, le flux d'options Home Assistant permet de modifier certains paramètres sans recréer l'entrée d'intégration.

Options disponibles :
- Intervalle de mise à jour, en secondes, pour l'interrogation Modbus.
- Chemin du périphérique de communication RS485 Modbus, uniquement pour les entrées Modbus RTU.

Lorsque les options sont enregistrées, Home Assistant recharge l'entrée d'intégration afin d'appliquer les nouveaux paramètres.

## Calcul de la température courante

La température courante est calculée à partir de deux sondes présentes dans le ballon : la température d'eau en position basse `T5L` et la température d'eau en position haute `T5U`.
Cette valeur peut être calculée de trois façons :
- Le maximum entre les deux sondes, comportement utilisé par défaut par l'afficheur de l'unité
- Le minimum entre les deux sondes
- La moyenne des deux sondes

![HA_temp_conf](png/config_temp_read.png)

# Fonctionnalités

- Intègre une API locale pour lire et écrire les registres Modbus Clivet
- Fournit des entités `water_heater`, `sensor`, `binary_sensor` et `switch`

## Water_heater

L'unité dispose de deux sources de chaleur : la pompe à chaleur (compresseur) et la résistance électrique. L'unité sélectionne automatiquement la source la plus adaptée pour chauffer l'eau à la température souhaitée.
La source de chaleur est sélectionnée automatiquement, mais il est aussi possible d'utiliser manuellement la résistance.

La source de chaleur par défaut est la pompe à chaleur. Si la température extérieure sort de la plage de fonctionnement de la pompe à chaleur, celle-ci s'arrête et l'unité active automatiquement la résistance électrique.
Lorsque la température extérieure revient dans la plage de fonctionnement de la pompe à chaleur, la résistance électrique est désactivée et la pompe à chaleur est réactivée automatiquement.

![Water_heater_entity](png/Water_Heater_entity.png)

### Mode vacances

Lorsque le bouton `VACATION` est activé (mode AWAY), l'appareil maintient l'eau à 15 °C pendant la période d'absence configurée. Cela permet d'économiser de l'énergie.
La durée par défaut du mode vacances est de 14 jours. Elle peut être réglée de 1 à 360 jours, __uniquement sur l'unité__.

## Capteurs et capteurs binaires

![sensors_entities](png/sensors_entities.png)

Les attributs suivants sont disponibles via les entités `sensor` :
- Vanne 4 voies (On/Off)
- Compresseur (On/Off)
- Courant du compresseur
- Température d'échappement du compresseur
- Temps de fonctionnement du compresseur (secondes)
- Température du condenseur
- État de dégivrage (On/Off)
- Température affichée (température courante affichée sur l'unité)
- Résistance électrique (On/Off)
- Température extérieure ambiante
- Eau chaude restante (segment 0-4)
- Température d'aspiration
- Température d'eau en position basse du ballon
- Température d'eau en position haute du ballon

![tank_sensors](png/sensors_tank_clivet.png)

### Diagnostic

![sensors_diag_entities](png/water_heater_diag_sensors_entities.png)

Les attributs suivants sont disponibles via les entités `sensor` de diagnostic :
- Alarme (On/Off)
- Connexion Modbus Clivet
- Code erreur
- Vitesse du ventilateur (Off/Low/Medium/High)
- Switch debug Modbus pour activer ou désactiver les trames Modbus dans `home_assistant.log`
- État du kit solaire (On/Off)
- Pompe à eau du panneau solaire (On/Off)
- État de connexion Wi-Fi (On/Off)
- Modèle
- Version du firmware PCB
- Version du firmware du contrôleur filaire

## Switch

![switches_entities](png/water_heater_switches_entities.png)

Les paramètres suivants peuvent être pilotés via les entités `switch` :
- Mode désinfection
- Mode télécommande
- Signal solaire EVU, utilisé pour déclarer la disponibilité d'un surplus photovoltaïque
- Unité (°C ou °F)

### Gestion Smart Grid

L'unité est certifiée Smart Grid Ready et dispose d'une logique de connexion à des appareils qui équilibrent les charges du réseau électrique et optimisent la consommation globale d'énergie.
La connexion est optionnelle. La fonction peut être activée depuis le clavier et est liée à l'entrée ON/OFF SG, qui reçoit un signal d'état du réseau électrique.
La fonction est activée par défaut, ne nécessite pas de configuration clavier et est liée à l'entrée ON/OFF EVU, qui reçoit un signal du compteur d'énergie indiquant une surproduction d'énergie gratuite pour l'unité.
L'unité est également configurée pour l'autoconsommation de l'énergie photovoltaïque surproduite, afin de stocker gratuitement de l'énergie thermique dans le ballon ECS.

L'intégration expose EVU comme switch Home Assistant pour la gestion du surplus photovoltaïque. Lorsque EVU est modifié depuis Home Assistant, l'intégration garde SG forcé à OFF et positionne le bit technique `Solar signal` sur `PANEL_CANNOT_WORK` afin que les bits de commande Modbus pilotent EVU/SG à la place des entrées solaires physiques. Le comportement exposé reste donc centré sur les deux états utiles côté utilisateur :
- EVU OFF : fonctionnement par défaut de l'unité.
- EVU ON : surplus photovoltaïque disponible, activation du mode économique décrit ci-dessous.

| Coût énergie    |  SG   | EVU      | Fonctionnement    |
|---              |:-:    |:-:       |---      |
| Gratuit         |  ON   | ON       | Le point de consigne est forcé à TS = 70 °C. La résistance électrique est activée si T5U < 65 °C et désactivée lorsque T5U ≥ 70 °C |
| Économique      |  OFF  | ON       | Le point de consigne est forcé à TS = 70 °C. La résistance électrique est activée si T5U < 65 °C et désactivée lorsque T5U ≥ 70 °C |
| Défaut          |  OFF  | OFF      | Fonctionnement par défaut |
| Cher            |  ON   | OFF      | Le cycle anti-légionelle sera effectué selon la configuration indiquée |

### Mode désinfection

En mode `Disinfect`, l'unité commence à chauffer l'eau à 70 °C afin de tuer les bactéries légionelles présentes dans le ballon.
Le mode se désactive lorsque 70 °C est atteint.

# Debug

Home Assistant n'affiche par défaut que les avertissements et erreurs dans la page Journaux. Les traces normales d'interrogation Modbus Clivet sont émises au niveau debug, elles ne sont donc visibles qu'après activation du debug pour l'intégration.

Sur les installations Home Assistant OS ou Supervised, Home Assistant peut ne plus dupliquer les logs vers `/config/home-assistant.log` par défaut. Si vous avez besoin de récupérer ce fichier, activez une fois l'option Core depuis la CLI Home Assistant :

```sh
ha core options --duplicate-log-file=true
ha core rebuild
ha core restart
```

Lors d'un rapport de bug, il est très utile d'inclure des logs de debug suffisants. Vous pouvez activer les logs de debug depuis la page de l'intégration Home Assistant, ou configurer manuellement les niveaux de logs comme suit :
```yaml
logger:
  default: warning
  logs:
    custom_components.clivet_bms: debug
    pymodbus: debug
```
