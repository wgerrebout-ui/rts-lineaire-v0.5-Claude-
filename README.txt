LE CHEMIN DES ROIS - jalon 0.5

Contenu : un couloir, deux bases (Royaume joueur / Horde IA), un heros par camp (Paladin / Berserker),
4 types d'unites, 4 attitudes (Tenir, Avancer, Retraite, Suivre), 3 sorts de heros, IA adverse (3 difficultes).

Commandes : pouce gauche = deplacer le heros ; a droite = attaque et 3 sorts ;
en haut = produire une unite (appui long = 5) ; en bas = attitude de l'armee.

Fichiers
  main.py        interface Kivy (dessin par canvas, touchers captes au niveau de la fenetre)
  corridor.py    moteur de jeu (Python pur, sans Kivy)
  assets_data.py / sounds_data.py   images et sons integres (issus du RTS)
  tests/         simulations sans interface (sim_test.py, api_test.py, fake_kivy_test.py)

Compilation : deposer ces fichiers a la racine du depot GitHub -> onglet Actions -> "Build APK"
-> telecharger l'artefact "cheminrois-apk".

Tests (facultatif, sur PC) : python tests/sim_test.py 10
Journal d'erreurs : menu > Journal, ou pause > Journal d'erreurs (fichier crash.log dans le dossier de l'appli).

v0.1.1 : captation des touchers renforcee (deux voies) + ligne de diagnostic en bas a gauche (dernier toucher et bouton touche) + cercle jaune sous chaque doigt.

v0.1.2 : deplacement du heros en profondeur (manette 2D), sorts nommes + ecran Aide (menu et pause), rythme ralenti de 15 %,
difficulte revue (Facile = adversaire nettement plus faible, Difficile = plus dur).

v0.1.3 : le heros n'encaisse plus tout (les ennemis preferent une unite proche ; attitude Suivre : corps a corps devant le heros, archers derriere).

v0.2 : progression du heros. Experience (ennemis morts pres du heros), niveaux 1 a 10 (+1 point de competence, + vie et degats),
3 sorts a 3 niveaux a apprendre (bouton + dore), ultime au niveau 6 (Benediction royale / Fureur de Gorak),
niveau et barre d'experience dans la barre du haut, aide en deux pages. Le heros adverse progresse aussi (moins vite en Facile).

v0.2.1 : les unites contournent un allie immobile (fin du blocage de la cavalerie derriere les archers) ;
coups du heros plus efficaces (+80 %) avec chiffres de degats, cible marquee (triangle rouge) et effets places a la bonne profondeur ;
ecran allege (plus de diagnostic ni de version en jeu, attitudes plus discretes) ; difficulte Normal/Difficile reajustee.

v0.2.2 : le heros n'est plus bloque par les unites ou heros ennemis (il les traverse, ralenti au contact) ; seule une base ennemie est solide.
Un heros qui revient a la vie apparait derriere sa base et est invulnerable 2,5 s (anneau dore).

v0.2.3 : attitude Suivre - les catapultes (comme les archers) restent derriere le heros ; difficulte Normal et Difficile relevee.

v0.3 : camps neutres (3 camps sur le bord haut du terrain, combattus par les heros seulement, retour apres 150 s),
objets (potion, cor de guerre, bottes, anneau, amulette ; 3 emplacements), boutique pres de sa base, objets trouves dans les camps,
heros adverse qui explore les camps de son cote et qui achete des objets. Icones des objets : items_data.py.

v0.3.1 : les unites attaquent les creatures neutres eveillees (et celles-ci attaquent aussi les unites) ; les unites au corps a corps ne sont plus
bloquees par les archers/catapultes ; creatures moins resistantes (loups 140 PV, brutes 400 PV) ; les sorts du heros atteignent un camp
meme depuis la route (portee en profondeur elargie).

v0.4 : 3 heros par faction (Royaume : Paladin, Capitaine, Archimage ; Horde : Berserker, Chasseur, Chaman), choix du camp et du heros avant
chaque partie, 6 heros avec sorts nouveaux (tir precis, ligne de fleches, entrave, foudre en chaine, bouclier, salve/tempete),
heros adverse tire au hasard. Aide : 5 pages.

v0.5 : deux nouvelles factions, Elfes de la nuit (violet) et Morts-vivants (gris-vert), chacune avec 4 unites et 3 heros (6 heros de plus).
Images obtenues par recoloration des images existantes : factions_data.py, genere par tools/make_factions.py.
Le camp adverse est tire au hasard parmi les trois autres factions. Aide : une page de sorts par faction.
