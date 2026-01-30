# Suivi de projet

## Descriptif

- Groupe 5 Équipe 4
- Nom d'équipe: CPASSORCIER

### Membres:

- Cyprien Mas
- Moncef Chmarkh
- Thomas Cornière
- Akram Al Moubarik
- Victor Coulet

### Forces et faiblesses:

*Indiquez ce que vous pensez être les forces et faiblesses de votre équipe. Ceci n'est pas évalué mais peut vous aider lors de la conception de votre planning et la répartition des tâches.*

## Répartition des tâches et Planning initial

Indiquez le responsable de la tâche et **les dates** estimées pour les versions suivantes:

- **V0**: premiers exemples pour tester et expérimenter, sans structure bien définie
- **V1**: code fonctionnel, structuré mais indépendant des autres tâches
- **V2**: code fonctionnel intégré à l'ensemble

Le responsable de tâche doit s'assurer que les dates sont respectées. Il n'est pas nécessairement le seul à travailler sur cette tâche.

**Attention**:
- Il faut un unique responsable par tâche
- La complétion de chaque tâche à la date indiquée sera vérifiée (tuteur / jury)
- Si vous **ajoutez une tâche** supplémentaire, pensez à **valider avec votre tuteur**

| Tâche                 | Responsable   | V0 (prévu) | V0 (réalisé) | V1 (prévu) | V1 (réalisé) | V2 (prévu) | V2 (réalisé) |
| -------               | ------------- | ----       | ----         | ----       | ----         | ---        | ---          |
| Conception robot      | Groupe        | 30/09      | 26/09        | 24/10      | 24/10        | 07/01      | 28/01        |
| Config. Rasberry      | Mas           | 30/09      | 30/09        | 24/10      | 14/10        | 24/10      | 14/10        |
| Contrôle déplacements | Coulet        | 14/10      | 14/10        | 12/11      | 12/11        | 19/12      | 07/01        |
| Logique ctrl et suivi | Chmarkh       | 14/10      | 14/10        | 12/11      | 12/11        | 16/01      | 28/01        |
| Interface. Web ctrl   | Al Moubarik   | 14/10      | 14/10        | 12/11      | 12/11        | 19/12      | 15/01        |
| Détection balises     | Cornière      | 14/10      | 14/10        | 24/10      | 24/10        | 19/12      | 07/01        |

**Attention**:
Pour la conception du robot, vous devrez:

- avoir votre plan au format **SVG** sur votre dépôt Git, en racine sous le nom **`plan_decoupe_GR_EQ.svg`** avec `GR` votre numéro de groupe et `EQ` votre numéro d'équipe;
- faire **valider** votre plan par votre **tuteur** (en séance ou hors séance);
- après validation, envoyer un mail à [**M. Bouhier**](mailto:mickael.bouhier@telecom-paris.fr) pour faire votre demande de découpe.

Ce plan devra être en ligne **au plus tard le 24/10/2025, sachant que le délai avant découpe est d'environ une semaine**.

*Note pour tuteur*: vérifier que le fichier est bien sur le Git.


## Planning final

**À compléter après l'évaluation intermédiaire**

Donnez par tâche les prochaines étapes et **tests** envisagés pour l'épreuve collaborative.
Ces tests ne sont pas nécessairement les mêmes que ceux des autres équipes du groupe.
Vous pouvez ajouter plusieurs entrées par tâche.

Les responsables des tâches définies dans le planning initial sont responsables des tests correspondants. Tout changement **doit être discuté et validé avec le tuteur**.


| Tâche                 | Responsable | Détails                                           | Date (prévu)   | Date (réalisé)      |
| ---------             | ---------   | ---------                                         | --------       | --------  |
| Contrôle déplacements | Victor      | Corriger dérive droite du robot                   | avant Janvier  | Janvier   |
| Contrôle déplacements | Victor      | Mise en place **tests de déplacement**            | Novembre       | Novembre  |
| Serveur Web           | Moncef      | Corriger bug bascule mode autonome et mode manuel | 12/11          | 12/11     |
| Interface Web         | Akram       | Améliorer réactivité pour pilotage manuel         | 16/01          | 16/01     |
| Interface Web         | Akram       | Corriger bugs d'affichage des logs                | 16/01          | 16/01     |
| Détection balises     | Thomas      | Diminuer latence dans le traitement               | 16/01          | 16/01     |
| Détection balises     | Thomas      | Mise en place **tests positionnement**            | 16/01          | 16/01     |
| Carte Wattmètre       | Cyprien     | Intégrer la carte wattmètre et la configurer      | JAnvier        | Janvier   |
| …                     | …           | …                                                 | …              | …         |


## Architecture

Détaillez ici l'architecture logicielle de votre programme **aux deux étapes d'évaluations**.
Vous pouvez vous appuyer sur un schéma.

Notez en particulier:

- les différentes phases algorithmiques (capture image, calibration, commandes moteurs, requêtes HTTP)
- le séquencement de ces phases (utilisation de _threads_, de _process_ indépendants, de tâches discrètes)
- le cas échéant, comment vos différents modules échangent-ils les données (via fichiers, sockets, objets partagés) et comment la concurrence entre threads/process est-elle gérée.

### Architecture évaluation intermédiaire

Le code principal importe les classes de fonctions des moteurs et de la caméra.

Dans notre architecture, on utilise deux threads. Le thread principal exécute le serveur HTTP : il gère les commandes reçues (manuel/auto, mouvements) et fournit l’état du robot. En parallèle, on lance un thread autonome dédié, qui tourne en continu et déclenche la séquence automatique dès que le mode passe à auto. C’est dans ce thread que le robot effectue toute la logique de navigation, de détection caméra et d’interaction avec l’API. Les deux threads partagent les mêmes variables globales (x, y, alpha, current_mode) : le serveur les lit, tandis que le thread autonome les met à jour.

Sécurité: Une variable d'état (current_mode) verrouille le contrôle : en mode "Manuel", le serveur transmet les ordres directement aux moteurs, alors qu'en mode "Auto", il bloque toute intervention humaine pour laisser l'algorithme de stratégie piloter seul.

Navigation : Le robot se déplace principalement à l'aveugle en suivant un itinéraire prédéfini (odométrie calculée avec les ticks des moteurs).


                          +----------------------------+
                          |       Interface Web        |
                          |         (client)           |
                          +-------------+--------------+
                                        |
                                        | (Requètes HTTP GET/POST)
                                        v
    +---------------------------------------------------------------+
    |                   Serveur HTTP (thread principal)             |
    |  - Gestion des commandes manuel/auto                          |
    |  - Accès à la position (x,y,alpha)                            |
    |  - Renvoi le statut JSON                                      |
    +----------------------+----------------------------------------+
                       | (écriture mode actuel,
                       |  lecture position)
                       v
        +----------------------------------+
        |  Thread Auto                     |
        |  - Surveille dans quel mode on   |
        |    est (manuel/auto)             |
        |  - Lance code_auto() dès qu'on   |
        |    passe en mode automatique     |
        +------------------+---------------+
                           |
                           v
    +----------------------------------------------------------------+
    |                   Séquence Autonome (code_auto)                |
    |  - Fonctions de repérage, détection balises (orientation vers  |
    |    l'intérieur du cercle ou extérieur en fonction du nombre de |
    |    drapeaux capturés )                                         |
    |  - Fonctions de déplacement / rotation                         |
    |  - capture image                                               |
    |  - requêtes API                                                |
    |  - Mises à jour position (x,y,alpha)                           |
    +-------------------+----------------------+---------------------+
                    |                      |
                    | (commandes moteurs)  | (acquisition)
                    v                      v
       +---------------------+      +------------------------+
       |   Module Moteurs    |      |   Module Caméra        |
       |                     |      |                        |
       +---------------------+      +------------------------+
                    |                      |
                    | (odométrie)          | (x,y,alpha, id)
                    +-----------+----------+
                                |
                                v
                    +---------------------------+
                    | Variable globales        |
                    | x, y, alpha, mode, cibles |
                    +---------------------------+


Retours et modifications à apporter : 


La nouvelle stratégie est explicitée dans le document architecture.md commun au groupe.


### Architecture évaluation finale

┌────────────────────────────────────────────────────────────┐
│                        PROCESSUS PYTHON                    │
│                                                            │
│  ┌──────────────┐        ┌──────────────────────────────┐ │
│  │ Serveur HTTP │◄──────►│     Gestion des états         │ │
│  │ (UI / API)   │        │  (mode, position, batterie)  │ │
│  └──────────────┘        └──────────────┬───────────────┘ │
│                                         │                 │
│                          ┌──────────────▼──────────────┐ │
│                          │    Superviseur Autonome      │ │
│                          │   (thread_auto_loop)         │ │
│                          └──────────────┬──────────────┘ │
│                                         │                 │
│                 ┌───────────────────────▼──────────────┐ │
│                 │        Logique Mission Auto           │ │
│                 │           (code_auto)                 │ │
│                 └──────────────┬───────────────┬───────┘ │
│                                │               │         │
│              ┌─────────────────▼───┐     ┌─────▼──────┐ │
│              │   Navigation        │     │ Vision     │ │
│              │ (goto, reperage)    │     │ (Caméra)   │ │
│              └──────────┬──────────┘     └─────┬──────┘ │
│                         │                      │        │
│            ┌────────────▼────────────┐   ┌─────▼──────┐ │
│            │ Contrôle déplacement     │   │ Capture    │ │
│            │ (moteurs, I2C)           │   │ drapeau    │ │
│            └────────────┬────────────┘   └────────────┘ │
│                         │                               │
│                   ┌─────▼─────┐                         │
│                   │ Batterie  │                         │
│                   │ Estimator │                         │
│                   └───────────┘                         │
│                                                            │
│          ┌────────────────────────────────────────────┐  │
│          │          Communication API distante         │  │
│          │   (Chef, attribution, publication état)    │  │
│          └────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────┘


## Tests

**A compléter après l'évaluation intermédiaire**

Détaillez dans cette section tous les tests mis en place pour valider votre code.
La forme est libre, mais vous devez documenter:

- ce que fait le test
- comment exécuter le test (ou une série de test) depuis la racine de votre dépôt Git.

Ces tests doivent vous permettre de valider rapidement qu'un bloc logiciel dans votre programme fonctionne comme prévu.
Il est donc **impératif** que le test utilise directement le code tel qu'utilisé dans votre programme, et non une copie de ce code.

Chaque tâche identifiée dans le planning initial **doit avoir** des tests associés. Pour la Raspberry, pensez à faire des scripts de réinstallation.

**Attention**, ces tests doivent:

- être exécutable de manière automatisée (si possible), c'est-à-dire sans intervention humaine autre que l'exécution de la ligne de commande initiale,
- pouvoir tourner sur n'importe quelle carte Raspberry, ne mettez aucun chemin de fichier en absolu dans votre code ou dans vos tests,
- si l'installation de dépendances particulières (par pip ou apt) pensez à l'indiquer ou ajouter un script de configuration initiale.

### Tests déplacement

Responsable: Victor

On teste ici la capacité à avancer et reculer de `dist` m et à tourner de `ang` degrés dans les deux sens. On cherche à avooir une erreur sur la distance réel parcouru et l'angle réel de la rotation inférieur à 3%. Pour cela en faisant le test on ajuste les différents paramètre du code pour vérifier ces conditions.

Lancement du test:
 



```bash
python3 Fct_test_controle_deplacement.py
```

### Tests camera (exemple)

Responsable: Thomas

On teste ici la capacité à calculer la position du robot à partir de deux images `A` et `B`, pour un résultat attendu `X`, `Y` avec une précision de `N` cm.

Lancement du test:

```bash
python3 test_pos.py A B X Y N
```

Le script retourne la valeur **0** si succès ou **1** si échec.

### Tests serveur suivi 


Responsables : Moncef (Serveur) et Akram (Web)

On teste ici la capacité à envoyer une requête de mise à jour de la position `X`, `Y` ainsi que de l'orientation `alpha` au serveur de suivi et à l'afficher dans l'interface web. 

Ce test était 

Lancement du test:
-Lancer sur raspberry le serveur (fichier test_pos_serveur.py)
-Lancer la mise à jour: 
```bash
python3 test_pos.py X Y alpha
```

Le script affiche un status "ok" si la rasp récupère bien la position. Ce test fonctionne, on peut modifer la position en temps réel sur l'interface par une requête.



### Tests client-serveur web (exemple)

On teste ici la capacité à calculer la position du robot à partir de deux images `A` et `B`, pour un résultat attendu `X`, `Y` avec une précision de `N` cm.

Lancement du test:

```bash
python3 test_pos.py A B X Y N
```

Le script retourne la valeur **0** si succès ou **1** si échec.








## Performances

Vitesse max en ligne droite = 11.3 cm/s
Temps envoi et reçu requête = 0.1 s
Temps de latence communication serveur web/robot = 0.2 s
Consommation estimée en pilotage automatique : 30 min
Consommation estimée en pilotage manuel : 30 min
Précision du déplacement en ligne droite : 97%

**Par exemple:**

- Temps de traitement Caméra+Aruco en images par secondes
- Latence traitement Caméra+Aruco + action moteur
- Latence moyenne des communications réseau (requêtes client/serveur, en local, en wifi, vers le serveur d'évaluation)
- Latence traitement Caméra+Aruco + réponse serveur
- Vitesse maximale de déplacement du robot en ligne droite, m/s
- Vitesse minimale de déplacement du robot en ligne droite, m/s >0
- Charge CPU moyenne en pilotage manuel
- Charge CPU moyenne en pilotage automatique
- Consommation estimée en pilotage manuel
- Consommation estimée en pilotage automatique

## Bilans

*Le bilan décrit votre analyse de ce qui a marché, ce qui n'a pas fonctionné, ce qu'il faut ou faudrait corriger. Il est à compléter immédiatement après chaque évaluation.*

### Bilan évaluation intermédiaire

Lors de cette phase, nous n'avons pas réussi à détecter de façon précise la position du robot à l'aide de la caméra. Comme notre fonction pour avancer était assez précise, nous avons décidé de nous positionner en déduisant notre position à partir de la position de départ et de la consigne que nous avons donnée au robot. Le parcours réalisé par notre robot était donc décidé avant l'évaluation intermédiaire. Cependant, lors du premier essai, notre robot a détecté une balise qui n'était pas dans sa zone : il a identifié la première balise dans la zone A au lieu de la zone B. Ceci est dû au fait que la balise n'était pas parfaitement centrée sur sa zone. Lors du deuxième essai, la balise a été replacée et cette fois notre robot l'a détectée au bon endroit. En revanche, la charge de la batterie de notre robot avait diminué, ce qui a fait que notre robot a commencé à dévier de sa trajectoire. Ainsi, à la fin du parcours, le robot n'a pas réussi à détecter la dernière balise. Cela vient principalement du fait que le robot n'était pas capable de se positionner à l'aide de la caméra et que les moteurs n'étaient pas asservis. Les erreurs d'avancement ont entraîné une déviation du robot par rapport à sa trajectoire.

### Bilan évaluation finale

On n'a pas réussi à capturer plus de deux drapeaux en une vague. 

#### Bilan Robot seul

Notre robot a réussi à se positionner, localiser des balises et communiquer au robot maître notre position et les balises localisées. Nous avons aussi reçu du robot maître l'attribution d'un drapeau à capturer, que nous avons capturé. En revanche, la localisation n'était pas très précise, et quand la balise était très éloignée, on avait tendance à donner une position un peu trop éloignée. De plus, nous avons rencontré un problème lorsqu'il s'agissait de capturer une balise vers le centre : comme notre robot en voyait plusieurs à la fois, il ne prenait pas la décision d'aller capturer celle qu'il fallait.

#### Bilan Coopération

Nous avons réussi à bien communiquer entre le robot maître et les autres robots : la position, les balises détectées et notre activité actuelle. En revanche, nous avons rencontré un problème lorsque certains robots ne parvenaient pas à réaliser leur tâche : tous les autres étaient bloqués en attendant que celui-ci ait fini, ce qui n'arrivait donc pas et nous forçait à recommencer à zéro.

## Détail des Tâches

Notez pour chaque tâche les expertises externes que vous avez sollicitées (autres élèves du groupe, 1A, 2A, enseignants),
les ressources bibliographiques utilisées et toutes autres remarques sur son fonctionnement.

Notez en particulier les différentes pistes techniques envisagées,
leurs avantages et inconvénients et les raisons de vos choix techniques (simplicité, qualité de la documentation, tutos, expérience passée, ...).

--------------------

### Tâche: Conception du robot

#### Expertises

- Dr X. Pert
- Mickaël Bouhier
- Louis Jachiet 

#### Bibliographie

Inspiration visuelle : 

- Photos et vidéos des robots des années antérieures.
- Robots présents dans la salle d'artefact.
- Youtube : C'est pas sorcier

Schémas de découpe : 

- http://foo.com: tuto sur l'utilisation de _Inkscape_
- Tutos youtube sur l'utilisation de Inkscape

#### Remarques & Fonctionnement

--------------------

### Tâche: Raspberry Pi, installation, configuration de la carte et l'environnement

#### Expertises
- Autres élèves responsables de la mission RaspberryPi dans le groupe.

#### Bibliographie

- Discourse (description détaillée de la configuration)
- https://pobot.org/Tutoriel-complet-sur-I2C.html

#### Remarques & Fonctionnement

--------------------

### Tâche: Contrôle des déplacements

#### Expertises

-Modulation à largeur d'impulsion
-Codeur incrémental à effet hall
-Correcteur propotionnel intégral

#### Bibliographie

-Fiches moteurs, informations sur Discourse

#### Remarques & Fonctionnement

L'asserviseement des moteurs a été réalisé après l'évaluation intermédiaire, et a grandement résolu les problèmes de déviation naturelle du robot lié à une différence de ticks entre les deux moteurs.

--------------------

### Tâche: Logique de suivi et contrôle

#### Expertises

-Autres élèves du groupe, et d'autres groupes, responsables de la mission Logique de suivi.
-Louis Jaschier

#### Bibliographie

- https://developer.mozilla.org/fr/docs/Web/HTTP/Reference/Methods pour l'utilisation des méthodes de requêtes

#### Remarques & Fonctionnement

--------------------

### Tâche: Interface Web de contrôle à distance

#### Expertises

#### Bibliographie

 - Tuto Graven youtube sur le codage d'un premier site web en html/css

#### Remarques & Fonctionnement

-Codage d'un premier site web puis intégration du code javascript.

--------------------

### Tâche: Détection des balises

#### Expertises

#### Bibliographie

Tuto et ressouurces en ligne, notamment sur l'installation de la caméra

#### Remarques & Fonctionnement


--------------------

### Tâche de groupe: Architecture logicielle

#### Expertises

#### Bibliographie

#### Remarques & Fonctionnement



## Suivi des séances

*Pour le suivi de vos séances, notez ce qui a été fait pendant la séance, et ce qui doit être préparé pour avant la prochaine séance.

### TH 1-2 (Séance 1)

#### Pendant la séance

-*- Présents: tous
-*- Tâches: 
-Découverte du matériel à disposition.
-Premières réflexions sur le design et l'agencement des pièces.
-Test de la caméra connectée à un ordinateur.
-Répartition des responsables de chaque tâche.
-Découverte du fonctionnement du Gitlab et des ressources numériques à disposition sur Discourse.


#### À prévoir pour la prochaine séance

### TH 3-4 (Séance 2)

#### Pendant la séance

-*-Présents: tous
-*-Taches: 
-Création clés publiques/privées de chaque membre.
-Rediscussion de la forme voulue pour le robot, positionnement des moteurs, de la batterie, architecture plutôt horizontale que verticale.
-Redéfinition des deadlines pour les V0, V1 de chaque tâche.
-Prendre connaissance des détails relatifs à chaque tâche par leurs responsables respectifs.

#### À prévoir pour la prochaine séance

### TH 5-6 (Séance 3)

#### Pendant la séance

-*-Présents: tous
-*-Taches: 
- Connection de la rasberry au réseau Wifi de l'école.
- V0 de la rasberry effectuée, connection de chacune des clés.
- Regroupement d'informations relatives à chaque tâche pour les informations. Premières recherches bibliographiques et structuration du déroulement de chaque tâche.


#### À prévoir pour la prochaine séance


### TH 7-8 (Séance 4)

#### Pendant la séance

-*-Taches: 
- Présentation de chaque tâche par leurs responsables.
- Confirmation du langage retenu et utilisé par le groupe (Python).
- Premières esquisses de plan du robot. 
- Idées de définition d'un thème pour le robot.
- Caméra opérationnelle, tests réalisés.


#### À prévoir pour la prochaine séance

-*-Pendant la semaine : réunion au Fablab avec les membres du groupe pour définir le thème et le design du robot final. 
Découpe et montage réalisés en carton, confirmant la structure retenue.
Etude de la hauteur de positionnement de la caméra compte tenu des paramètres des balises et marqueurs et de leurs prototypes trouvés au Fablab.
-*-Individuellement : Ecriture de codes et tests pour les rôles de [Contrôle et suivi] et [Interface Web].


### TH 9-10 (Séance 5)

#### Pendant la séance

-*- Présents : Tous
-*- Tâches : 
- Découverte du logiciel Inkscape
- Conception des plans SVG (de chaque pièce individuellement puis montage du plan final)


#### À prévoir pour la prochaine séance


### TH 10-11 (Séance 6)

#### Pendant la séance

-*- Présents : Tous
-*- Tâches : 
- Découpe du robot
- Montage des premières pièces et collage
- Aléas d'imprécisions au découpage
- Premiers tests de fonctionnement des moteurs

#### À prévoir pour la prochaine séance

### TH 12-13 (Séance 7-8)

#### Pendant la séance

-*- Présents : Tous
-*- Tâches : 
- Mise en commun du travail individuel de chacun. 
- Implémentation des codes de chacun dans la rasberry
- Tests Caméra : opérationnelle
- Tests interface web : fonctionnelle
- Tests serveur web : Mode manuel fonctionnel.
- Reflexion sur la stratégie du mode automatique compte tenu des exigences de l'évaluation intermédiaire : 
- Écriture des codes de suivi automatique.

#### À prévoir pour la prochaine séance


### Séance 9

#### Pendant la séance

-*- Présents : Tous
-*- Tâches : 
- Epreuve intermédiaire

#### À prévoir pour la prochaine séance

### Séance 10

#### Pendant la séance

-*- Présents : Tous
-*- Tâches : 
- Bilan du déroulé de l'épreuve intermédiaire
- Configuration de la RasberryPi directement sur le GIT
- Réunion avec tous les membres du groupe pour discuter de la stratégie pour l'épreuve finale.
- Préparation du diaporama de présentation de la stratégie aprouvée par tous les membres du groupe
- Décision d'aide de chaque groupe sur la/les tâches qui leurs ont le plus posé problème.

#### À prévoir pour la prochaine séance


### Séance 11

#### Pendant la séance

-*- Présents : Tous
-*- Tâches : 
- Configuration de la carte Wattmètre
- Premiers tests de correction de dérive du robot (moteurs) liée à la batterie.
- Configuration de git pour tous les membres de l'équipe
- Présentation de la stratégie globale du groupe et feedback retenu
- Décision d'abandonner l'idée de fixer des balises de repérage sur les robots (pour éviter les collisions), car il 
n'est pas possible pour toutes les équipes de se déplacer tout en utilisant la détection de la caméra.
-On conserve tout de même la stratégie initiale qui est de réaliser un premier repérage de tous les drapeaux 
initialement, et de faire se déplacer tous les robots en même temps (efficacité).


#### À prévoir pour la prochaine séance

Préparation d'une version V3 d'un diagramme d'architecture du groupe.

### Séance 12

#### Pendant la séance

- Présentation du diagramme d'architecture aux autres groupes et au tuteur.
- Discussion avec les autres groupes d'un potentiel threading pour la caméra, suite à laquelle nous avons décidé d'essayer de le rendre fonctionnel. Nous avons finalement chosi de ne pas le faire, car la caméra devenait capricieuse pour la plupart des groupes lorsque deux threading étaient actifs en même temps. 
- Nous avons avancé sur le design du robot (dessiné les plans pour la seconde découpe : murs + toit).
- Réflexion sur le code des moteurs, notamment avancée sur l'asservissement des moteurs en fonction de la différence de ticks.

#### À prévoir pour la prochaine séance

### Séance 13

#### Pendant la séance

- Reconnection de la raspberryPi au wifi de l'école et modification du certificat.
- Développement de tests pour les moteurs et recalibration des coefficients pour la version post-asservissement. 
- Optimisation des fonctions de déplacements, et des angles (fonction de rotation), pour améliorer la précision angulaire et distancielle.
- Première installation de la carte moteur et compréhension de son fonctionnement

#### À prévoir pour la prochaine séance

### Séance 14

#### Pendant la séance

- Présentation aux autres groupes de l'état d'avancement de notre planning.
- Tests et configuration de la carte moteur (jauge de batterie)
- Début d'implémentation de la carte wattmètre sur l'interface web

#### À prévoir pour la prochaine séance

### Séance 15

#### Pendant la séance

- Impression de la planche finale et remontage du robot
- Impression des murs et de la décoration du robot.
- Conception du flyer du robot
- Design du dossard jaune du groupe.
- Tests finaux moteurs
- Tests position et envoi sur l'interface web fonctionnels

#### À prévoir pour la prochaine séance

### Séance 16

#### Pendant la séance

- Ajouts finaux sur le design du robot.
- Tests individuels des envois serveurs et débuggage
- Tests caméra et calibration (repérage et scan des drapeaux présents sur le circuit).
- Tests en groupe de la stratégie

#### À prévoir pour la prochaine séance