"""Le Chemin des Rois - moteur de jeu (Python pur, sans Kivy, testable par simulation).

Le champ de bataille est un couloir (axe x). Equipe 0 a gauche (joueur), equipe 1 a droite.
L'interface (main.py) ne fait que lire l'etat du moteur et lui envoyer des ordres.
"""
import copy
import random
from bisect import bisect_left

VERSION = '0.5'

STEP = 1.0 / 30            # pas de simulation (s)
LENGTH = 2400.0            # longueur du couloir
BASE_X = (100.0, LENGTH - 100.0)
BASE_R = 60.0              # demi-largeur d'une base
BASE_HP = 5500.0
BASE_ARMOR = 2
BASE_DMG_MULT = 2.0        # les bases encaissent mal : une poussée réussie doit conclure la partie
BASE_RNG = 210.0           # portee du tir de defense de la base
BASE_DMG = 16.0
POP_MAX = 30               # unites par camp (hors heros)
LANES = 5                  # files paralleles (purement spatial : evite l'empilement)
GOLD_START = 220.0
INCOME = 14.0              # or par seconde
BOUNTY = 0.25              # part du cout recuperee par le camp qui tue
HERO_BOUNTY = 100
HERO_REVIVE_T = 12.0       # delai avant le retour du heros (s)
HERO_REVIVE_COST = 100     # or paye au retour
TIME_SCALE = 0.85          # rythme general du jeu (1.0 = vitesse d'origine)
HERO_AGGRO = 45.0          # les ennemis preferent une unite proche au heros (celui-ci ne doit pas tout encaisser)
SIDESTEP = 2.5             # vitesse de contournement d'un allie immobile (files / s)
UNIT_YMAX = 2.4
HERO_ATK_SCALE = 1.0       # les coups du heros ne sont pas ralentis comme ceux des unites (DMG_SCALE)
DEPTH_K = 3.5              # cout de portee par file d'ecart en profondeur (concerne les heros)
HERO_REVIVE_SAFE = 2.5      # invulnerabilite du heros apres son retour a la vie (s)
HERO_CONTACT_SLOW = 0.6    # un heros au contact d'un ennemi est ralenti, jamais bloque
HERO_YMIN = -2.6
CAMP_AGGRO = 160.0         # un heros qui s'approche a moins de cette distance (2D) reveille le camp
CAMP_LEASH = 460.0         # au-dela, les creatures abandonnent la poursuite et rentrent
CAMP_RESPAWN = 150.0       # delai avant le retour d'un camp vaincu (s)
MOB_PRIORITY = 40.0        # le heros prefere une unite ennemie proche a une creature neutre
DEPTH_REACH = 4.5          # ecart de profondeur maximal pour qu'un sort du heros touche
SHOP_R = 240.0             # distance a sa base pour acheter
INV_SLOTS = 3
HERO_YMAX = 3.8            # profondeur maximale du heros (en files, de -2.6 a +2.6)
HERO_VY = 3.0              # vitesse de deplacement en profondeur (files / s)
SUDDEN_T = 720.0           # apres 12 min, les deux bases s'affaiblissent (evite les parties sans fin)
HERO_MAXLV = 10
XP_TOTAL = (0, 60, 140, 240, 360, 500, 660, 840, 1040, 1260)   # experience totale pour etre niveau 1..10
XP_UNIT = {'soldier': 10, 'archer': 10, 'knight': 18, 'heavy': 25}
XP_HERO = 100              # experience gagnee en tuant le heros adverse
XP_RANGE = 450.0           # un ennemi qui meurt a moins de cette distance du heros lui rapporte de l'experience
HERO_HP_LVL = 0.08         # +8 % de vie par niveau
HERO_DMG_LVL = 0.06        # +6 % de degats par niveau
ULT_LEVEL = 6              # niveau de heros requis pour l'ultime
RALLY = 380.0              # distance a la base ou l'armee tient sa position
QUEUE_MAX = 6
DMG_SCALE = 0.55           # ralentit les combats (les armees s'accumulent au lieu de se renouveler au compte-gouttes)

STANCES = ('hold', 'advance', 'retreat', 'follow')
STANCE_NAMES = {'hold': 'Tenir', 'advance': 'Avancer', 'retreat': 'Retraite', 'follow': 'Suivre'}
KINDS = ('soldier', 'archer', 'knight', 'heavy')

# --------------------------------------------------------------------------- caracteristiques
# Reprises du RTS ; cout converti en or (bois + minerai), temps de fabrication divise par 4.
UNITS = {
    'soldier': dict(label='Soldat', hp=110, speed=78, dmg=12, rng=24, cd=0.9, cost=75, time=2.0, r=13, armor=2),
    'archer': dict(label='Archer', hp=50, speed=85, dmg=9, rng=140, cd=1.1, cost=80, time=2.0, r=11, armor=0),
    'knight': dict(label='Cavalier', hp=120, speed=135, dmg=16, rng=26, cd=1.0, cost=140, time=3.0, r=16, armor=1),
    'heavy': dict(label='Unité lourde', hp=240, speed=60, dmg=30, rng=32, cd=1.5, cost=180, time=4.0, r=19, armor=3),
}
# bonus de degats (attaquant, cible)
BONUS = {('soldier', 'knight'): 1.5, ('knight', 'archer'): 1.6, ('archer', 'soldier'): 1.5,
         ('heavy', 'soldier'): 1.3, ('archer', 'heavy'): 1.4, ('knight', 'heavy'): 0.8}
BUILD_MULT = {'archer': 0.4, 'knight': 0.8, 'heavy': 2.0, 'hero': 0.5}

FACTIONS = {
    'kingdom': dict(name="Royaume d'Aurèle", short='Royaume',
                    units=dict(soldier='Fantassin', archer='Archer', knight='Chevalier', heavy='Catapulte')),
    'horde': dict(name='Horde de Gorak', short='Horde',
                  units=dict(soldier='Grunt', archer='Chasseur', knight='Chevaucheur de loup', heavy='Ogre')),
    'nightelf': dict(name='Elfes de la nuit', short='Elfes de la nuit',
                     units=dict(soldier='Sentinelle', archer='Archère de la lune', knight='Cavalier-cerf', heavy='Ancien')),
    'undead': dict(name='Morts-vivants', short='Morts-vivants',
                   units=dict(soldier='Squelette', archer='Archer squelette', knight='Chevalier maudit', heavy='Abomination')),
}


FACTION_ORDER = ('kingdom', 'horde', 'nightelf', 'undead')


def make_stats(fac):
    u = copy.deepcopy(UNITS)
    for k, v in FACTIONS[fac]['units'].items():
        u[k]['label'] = v
    if fac == 'kingdom':
        u['heavy'].update(hp=120, speed=52, dmg=34, rng=230, cd=2.6, armor=0, r=18, cost=220, bmult=2.5, splash=45)
    elif fac == 'horde':
        u['soldier'].update(hp=125, dmg=14, cost=65)
        u['knight'].update(speed=150, hp=110)
        u['archer'].update(hp=40, rng=120)
        u['heavy'].update(hp=260, dmg=32, cost=170)
    elif fac == 'nightelf':
        u['soldier'].update(hp=112, dmg=13, cost=70, speed=84, armor=3)
        u['archer'].update(hp=52, rng=175, dmg=12, cost=80)
        u['knight'].update(hp=128, speed=150, dmg=17, cost=130)
        u['heavy'].update(hp=340, speed=58, dmg=28, rng=34, cd=1.6, armor=5, regen=3.0, r=20, cost=185)
    elif fac == 'undead':
        u['soldier'].update(hp=98, dmg=13, cost=55)
        u['archer'].update(hp=44, rng=140, dmg=10, cost=70)
        u['knight'].update(hp=140, speed=128, dmg=18, armor=2, cost=150)
        u['heavy'].update(hp=300, speed=58, dmg=28, armor=2, cost=175, splash=35)
    return u


# effets temporaires : multiplicateurs de degats (dmg), de vitesse d'attaque (aspd), de deplacement (speed)
BUFFS = {
    'valor1': dict(dmg=1.2), 'valor2': dict(dmg=1.3), 'valor3': dict(dmg=1.4),
    'warcry1': dict(aspd=1.25, speed=1.05), 'warcry2': dict(aspd=1.4, speed=1.1), 'warcry3': dict(aspd=1.55, speed=1.15),
    'rage1': dict(dmg=1.3, speed=1.15), 'rage2': dict(dmg=1.5, speed=1.25), 'rage3': dict(dmg=1.7, speed=1.35),
    'slow1': dict(speed=0.6, aspd=0.85), 'slow2': dict(speed=0.5, aspd=0.75), 'slow3': dict(speed=0.4, aspd=0.65),
    'ward1': dict(taken=0.8), 'ward2': dict(taken=0.7), 'ward3': dict(taken=0.6),
    'bless': dict(taken=0.55),
    'horn': dict(dmg=1.25, aspd=1.15),
    'fury': dict(dmg=1.5, aspd=1.4, speed=1.15),
}

# Creatures neutres : elles ne combattent que les heros, hors de la route (profondeur 3.4).
MOBS = {
    'wolf': dict(label='Loup sauvage', hp=140, speed=95, dmg=12, rng=26, cd=1.0, armor=1, r=12, xp=22, gold=18,
                 icon='ic_sylvan_knight_0'),
    'brute': dict(label='Brute', hp=400, speed=70, dmg=22, rng=32, cd=1.4, armor=3, r=18, xp=60, gold=60,
                  icon='ic_sylvan_heavy_0'),
}
CAMP_Y = 3.4
CAMPS = [
    dict(x=760.0, tier=1, mobs=('wolf', 'wolf', 'wolf')),
    dict(x=1200.0, tier=2, mobs=('brute', 'wolf', 'wolf')),
    dict(x=1640.0, tier=1, mobs=('wolf', 'wolf', 'wolf')),
]

# Objets : 'use' = consommable (touche sur l'emplacement), sinon bonus permanent tant qu'il est porte.
ITEMS = {
    'potion': dict(name='Potion de soin', icon='it_potion', cost=70, use=True,
                   desc='Rend 40 % de la vie du héros.'),
    'horn': dict(name='Cor de guerre', icon='it_horn', cost=130, use=True,
                 desc="Armée proche : +25 % de dégâts et +15 % de vitesse d'attaque pendant 10 s."),
    'boots': dict(name='Bottes de vitesse', icon='it_boots', cost=160, use=False,
                  desc='Héros : +15 % de vitesse de déplacement.'),
    'ring': dict(name='Anneau de force', icon='it_ring', cost=230, use=False,
                 desc='Héros : +20 % de dégâts.'),
    'amulet': dict(name='Amulette de vie', icon='it_amulet', cost=230, use=False,
                   desc='Héros : +25 % de vie maximale.'),
}
ITEM_ORDER = ('potion', 'horn', 'boots', 'ring', 'amulet')
ITEM_DROPS = {1: (('potion', 50), ('horn', 20), ('boots', 15), ('ring', 8), ('amulet', 7)),
              2: (('potion', 20), ('horn', 25), ('boots', 15), ('ring', 20), ('amulet', 20))}

# Heros (un par faction pour le jalon 0.1 ; 3 emplacements de sorts + 1 ultime reserve pour la suite).
# 'lvl' = niveau requis (inutilise en 0.1 : tout est debloque), l'ultime viendra au jalon 0.2.
HEROES = {
    'kingdom': [
        dict(name='Paladin', role='Tank et soutien', blurb="Robuste : il tient la ligne, soigne et renforce l'armée.",
             icon='knight', scale=1.45, hp=560, speed=112, dmg=28, rng=34, cd=0.9, armor=4, r=18,
             spells=[
                 dict(kind='cleave', name='Coup sacré', short='Frappe', icon='i_amove', cd=6.0, maxlv=3, dmg=60, reach=105,
                      desc='Frappe puissante devant le héros : blesse tous les ennemis proches devant lui. +30 % de dégâts par niveau.'),
                 dict(kind='valor', name='Vaillance', short='Vaillance', icon='ab_k', cd=15.0, maxlv=3, dur=8.0, radius=300,
                      desc="L'armée proche inflige 20 / 30 / 40 % de dégâts en plus pendant 8 s (niveaux 1 / 2 / 3)."),
                 dict(kind='heal', name='Prière', short='Soin', icon='ab_s', cd=20.0, maxlv=3, heal=55, hero_heal=100, radius=260,
                      desc='Soigne le héros et les alliés proches. +30 % de soin par niveau.'),
             ],
             ultimate=dict(kind='bless', name='Bénédiction royale', short='Bénédiction', icon='em_kingdom', cd=60.0,
                           maxlv=1, dur=10.0, radius=380, heal=0.30,
                           desc="Soigne 30 % de la vie de l'armée proche et réduit de près de moitié les dégâts qu'elle subit pendant 10 s.")),
        dict(name='Capitaine', role='Tireur', blurb='Attaque à distance : tirs précis, lignes de flèches et entraves.',
             icon='archer', scale=1.5, hp=380, speed=110, dmg=19, rng=150, cd=0.8, armor=1, r=14,
             spells=[
                 dict(kind='snipe', name='Tir précis', short='Tir précis', icon='i_rect', cd=6.0, maxlv=3, dmg=100, range=320,
                      desc="Un tir très puissant sur l'ennemi le plus proche. +30 % de dégâts par niveau."),
                 dict(kind='cleave', name='Pluie de flèches', short='Flèches', icon='i_amove', cd=9.0, maxlv=3, dmg=55, reach=280,
                      desc='Une volée sur une longue ligne devant le héros : blesse tous les ennemis touchés. +30 % de dégâts par niveau.'),
                 dict(kind='slowfield', name='Entrave', short='Entrave', icon='i_idle', cd=14.0, maxlv=3, dur=4.0, radius=200,
                      offset=160,
                      desc='Ralentit fortement les ennemis dans une zone devant le héros (ils avancent et frappent plus lentement).'),
             ],
             ultimate=dict(kind='barrage', name='Salve royale', short='Salve', icon='i_army', cd=60.0, maxlv=1, dmg=170,
                           radius=260, offset=240,
                           desc='Une salve dévastatrice sur une grande zone devant le héros.')),
        dict(name='Archimage', role='Mage', blurb='Foudre en chaîne, explosions et boucliers pour toute l\'armée.',
             icon='healer', scale=1.5, hp=410, speed=100, dmg=22, rng=130, cd=1.0, armor=1, r=13,
             spells=[
                 dict(kind='chain', name='Éclair', short='Éclair', icon='i_star', cd=6.0, maxlv=3, dmg=75, range=300,
                      desc="La foudre frappe les ennemis les plus proches l'un après l'autre : 3 cibles, puis 4, puis 5."),
                 dict(kind='whirl', name='Nova', short='Nova', icon='i_book', cd=9.0, maxlv=3, dmg=65, radius=130,
                      desc='Une onde de choc autour du héros. +30 % de dégâts par niveau.'),
                 dict(kind='ward', name='Bouclier', short='Bouclier', icon='ab_s', cd=16.0, maxlv=3, dur=6.0, radius=300,
                      desc="L'armée proche subit 20 / 30 / 40 % de dégâts en moins pendant 6 s."),
             ],
             ultimate=dict(kind='barrage', name='Tempête arcanique', short='Tempête', icon='em_sylvan', cd=60.0, maxlv=1,
                           dmg=190, radius=320, offset=120,
                           desc='Une tempête de magie autour et devant le héros : dégâts énormes à tous les ennemis dans la zone.')),
    ],
    'horde': [
        dict(name='Berserker', role='Combattant', blurb='Féroce : tourbillons et rage au corps à corps.',
             icon='knight', scale=1.45, hp=620, speed=118, dmg=32, rng=34, cd=0.85, armor=2, r=18,
             spells=[
                 dict(kind='whirl', name='Tourbillon', short='Tourbillon', icon='i_amove', cd=7.0, maxlv=3, dmg=55, radius=105,
                      desc='Frappe tous les ennemis autour du héros. +30 % de dégâts par niveau.'),
                 dict(kind='warcry', name='Cri de guerre', short='Cri guerre', icon='ab_h', cd=15.0, maxlv=3, dur=8.0, radius=300,
                      desc="L'armée proche attaque 25 / 40 / 55 % plus vite et avance un peu plus vite pendant 8 s."),
                 dict(kind='rage', name='Rage', short='Rage', icon='i_star', cd=16.0, maxlv=3, dur=8.0, heal=50,
                      desc='Le héros inflige 30 / 50 / 70 % de dégâts en plus, avance plus vite pendant 8 s et récupère de la vie.'),
             ],
             ultimate=dict(kind='fury', name='Fureur de Gorak', short='Fureur', icon='em_horde', cd=60.0, maxlv=1, dur=10.0,
                           radius=380,
                           desc="L'armée proche inflige 50 % de dégâts en plus, attaque 40 % plus vite et avance 15 % plus vite pendant 10 s.")),
        dict(name='Chasseur', role='Tireur', blurb='Attaque à distance : lances empoisonnées, salves et cris de traque.',
             icon='archer', scale=1.5, hp=330, speed=112, dmg=17, rng=140, cd=0.8, armor=1, r=14,
             spells=[
                 dict(kind='snipe', name='Lance empoisonnée', short='Lance', icon='i_rect', cd=6.0, maxlv=3, dmg=80, range=320,
                      desc="Un jet de lance très puissant sur l'ennemi le plus proche. +30 % de dégâts par niveau."),
                 dict(kind='cleave', name='Salve', short='Salve', icon='i_amove', cd=8.0, maxlv=3, dmg=50, reach=260,
                      desc='Une volée de javelots sur une longue ligne devant le héros. +30 % de dégâts par niveau.'),
                 dict(kind='warcry', name='Cri de traque', short='Cri traque', icon='ab_h', cd=15.0, maxlv=3, dur=8.0, radius=300,
                      desc="L'armée proche attaque 25 / 40 / 55 % plus vite et avance un peu plus vite pendant 8 s."),
             ],
             ultimate=dict(kind='barrage', name='Pluie de lames', short='Lames', icon='i_army', cd=60.0, maxlv=1, dmg=170,
                           radius=250, offset=230,
                           desc='Une pluie de lames sur une grande zone devant le héros.')),
        dict(name='Chaman', role='Soutien et foudre', blurb='Foudre, soins et frénésie : il porte l\'armée.',
             icon='healer', scale=1.5, hp=390, speed=100, dmg=18, rng=130, cd=1.0, armor=0, r=13,
             spells=[
                 dict(kind='chain', name='Foudre', short='Foudre', icon='i_star', cd=6.0, maxlv=3, dmg=60, range=300,
                      desc="La foudre frappe les ennemis les plus proches l'un après l'autre : 3 cibles, puis 4, puis 5."),
                 dict(kind='heal', name='Totem de soin', short='Totem', icon='ab_s', cd=18.0, maxlv=3, heal=55, hero_heal=90,
                      radius=260, desc='Soigne le héros et les alliés proches. +30 % de soin par niveau.'),
                 dict(kind='valor', name='Soif de sang', short='Soif sang', icon='ab_h', cd=15.0, maxlv=3, dur=8.0, radius=300,
                      desc="L'armée proche inflige 20 / 30 / 40 % de dégâts en plus pendant 8 s."),
             ],
             ultimate=dict(kind='barrage', name='Tempête de foudre', short='Tempête', icon='em_horde', cd=60.0, maxlv=1,
                           dmg=180, radius=300, offset=120,
                           desc='Des éclairs sur une grande zone autour et devant le héros.')),
    ],
}


HEROES['nightelf'] = [
    dict(name='Prêtresse', role='Tireuse', blurb='Archère de la lune : flèches stellaires, aura et entraves.',
         icon='archer', scale=1.5, hp=420, speed=112, dmg=21, rng=150, cd=0.8, armor=1, r=14,
         spells=[
             dict(kind='snipe', name='Flèche stellaire', short='Étoile', icon='i_rect', cd=6.0, maxlv=3, dmg=110, range=320,
                  desc="Une flèche très puissante sur l'ennemi le plus proche. +30 % de dégâts par niveau."),
             dict(kind='valor', name='Aura de lune', short='Aura', icon='ab_n', cd=15.0, maxlv=3, dur=8.0, radius=300,
                  desc="L'armée proche inflige 20 / 30 / 40 % de dégâts en plus pendant 8 s."),
             dict(kind='slowfield', name='Entrave lunaire', short='Entrave', icon='i_idle', cd=14.0, maxlv=3, dur=4.0,
                  radius=200, offset=160,
                  desc='Ralentit fortement les ennemis dans une zone devant le héros.'),
         ],
         ultimate=dict(kind='barrage', name="Pluie d'étoiles", short='Étoiles', icon='em_nightelf', cd=60.0, maxlv=1, dmg=170,
                       radius=260, offset=240, desc='Une pluie d\'étoiles sur une grande zone devant le héros.')),
    dict(name='Gardien', role='Tank et soin', blurb='Un ancien de la forêt : racines, écorce et régénération.',
         icon='heavy', scale=1.25, hp=850, speed=108, dmg=35, rng=34, cd=1.0, armor=5, r=20,
         spells=[
             dict(kind='slowfield', name='Racines', short='Racines', icon='i_idle', cd=12.0, maxlv=3, dur=4.0, radius=140,
                  offset=60, desc='Des racines immobilisent à moitié les ennemis tout proches du héros.'),
             dict(kind='ward', name='Écorce', short='Écorce', icon='ab_n', cd=16.0, maxlv=3, dur=6.0, radius=300,
                  desc="L'armée proche subit 20 / 30 / 40 % de dégâts en moins pendant 6 s."),
             dict(kind='heal', name='Régénération', short='Soin', icon='ab_s', cd=18.0, maxlv=3, heal=55, hero_heal=120,
                  radius=260, desc='Soigne le héros et les alliés proches. +30 % de soin par niveau.'),
         ],
         ultimate=dict(kind='bless', name='Éveil des arbres', short='Éveil', icon='em_nightelf', cd=60.0, maxlv=1, dur=10.0,
                       radius=380, heal=0.30,
                       desc="Soigne 30 % de la vie de l'armée proche et réduit de près de moitié les dégâts qu'elle subit pendant 10 s.")),
    dict(name='Traqueur', role='Combattant agile', blurb='Rapide et mortel : lames, danse et fureur de la nuit.',
         icon='soldier', scale=1.45, hp=450, speed=125, dmg=26, rng=34, cd=0.8, armor=2, r=16,
         spells=[
             dict(kind='cleave', name="Lame d'ombre", short='Lame', icon='i_amove', cd=6.0, maxlv=3, dmg=60, reach=110,
                  desc='Frappe tous les ennemis proches devant le héros. +30 % de dégâts par niveau.'),
             dict(kind='whirl', name='Danse des lames', short='Danse', icon='i_amove', cd=8.0, maxlv=3, dmg=55, radius=105,
                  desc='Frappe tous les ennemis autour du héros. +30 % de dégâts par niveau.'),
             dict(kind='rage', name='Fureur nocturne', short='Fureur', icon='i_star', cd=16.0, maxlv=3, dur=8.0, heal=50,
                  desc='Le héros inflige 30 / 50 / 70 % de dégâts en plus, avance plus vite pendant 8 s et récupère de la vie.'),
         ],
         ultimate=dict(kind='fury', name='Métamorphose', short='Métamorph.', icon='em_nightelf', cd=60.0, maxlv=1, dur=10.0,
                       radius=380,
                       desc="L'armée proche inflige 50 % de dégâts en plus, attaque 40 % plus vite et avance 15 % plus vite pendant 10 s.")),
]
HEROES['undead'] = [
    dict(name='Chevalier noir', role='Combattant', blurb="Un champion maudit : aura impie et pacte de sang.",
         icon='knight', scale=1.45, hp=580, speed=112, dmg=29, rng=34, cd=0.9, armor=3, r=18,
         spells=[
             dict(kind='cleave', name='Frappe glaciale', short='Glaciale', icon='i_amove', cd=6.0, maxlv=3, dmg=60, reach=105,
                  desc='Frappe tous les ennemis proches devant le héros. +30 % de dégâts par niveau.'),
             dict(kind='valor', name='Aura impie', short='Aura', icon='ab_u', cd=15.0, maxlv=3, dur=8.0, radius=300,
                  desc="L'armée proche inflige 20 / 30 / 40 % de dégâts en plus pendant 8 s."),
             dict(kind='rage', name='Pacte de sang', short='Pacte', icon='i_star', cd=16.0, maxlv=3, dur=8.0, heal=60,
                  desc='Le héros inflige 30 / 50 / 70 % de dégâts en plus, avance plus vite pendant 8 s et récupère de la vie.'),
         ],
         ultimate=dict(kind='fury', name='Armée des damnés', short='Damnés', icon='em_undead', cd=60.0, maxlv=1, dur=10.0,
                       radius=380,
                       desc="L'armée proche inflige 50 % de dégâts en plus, attaque 40 % plus vite et avance 15 % plus vite pendant 10 s.")),
    dict(name='Nécromancien', role='Mage', blurb='Foudre de mort, malédictions et armures d\'os.',
         icon='healer', scale=1.5, hp=400, speed=100, dmg=21, rng=130, cd=1.0, armor=1, r=13,
         spells=[
             dict(kind='chain', name='Éclair de mort', short='Éclair', icon='i_star', cd=6.0, maxlv=3, dmg=70, range=300,
                  desc="La foudre frappe les ennemis les plus proches l'un après l'autre : 3 cibles, puis 4, puis 5."),
             dict(kind='slowfield', name='Malédiction', short='Malédiction', icon='i_idle', cd=14.0, maxlv=3, dur=4.0,
                  radius=200, offset=150, desc='Ralentit fortement les ennemis dans une zone devant le héros.'),
             dict(kind='ward', name="Armure d'os", short='Armure', icon='ab_u', cd=16.0, maxlv=3, dur=6.0, radius=300,
                  desc="L'armée proche subit 20 / 30 / 40 % de dégâts en moins pendant 6 s."),
         ],
         ultimate=dict(kind='barrage', name='Fléau', short='Fléau', icon='em_undead', cd=60.0, maxlv=1, dmg=190, radius=320,
                       offset=120, desc='Une vague de mort autour et devant le héros : dégâts énormes à tous les ennemis dans la zone.')),
    dict(name='Pestilent', role='Tank et poison', blurb='Une masse de chair pourrie : nuage de peste et festin.',
         icon='heavy', scale=1.25, hp=740, speed=92, dmg=30, rng=34, cd=1.1, armor=4, r=20,
         spells=[
             dict(kind='whirl', name='Nuage de peste', short='Peste', icon='i_diff', cd=8.0, maxlv=3, dmg=55, radius=130,
                  desc='Un nuage toxique frappe tous les ennemis autour du héros. +30 % de dégâts par niveau.'),
             dict(kind='slowfield', name='Pourriture', short='Pourriture', icon='i_idle', cd=12.0, maxlv=3, dur=4.0, radius=160,
                  offset=40, desc='Ralentit fortement les ennemis tout proches du héros.'),
             dict(kind='heal', name='Festin', short='Festin', icon='ab_u', cd=18.0, maxlv=3, heal=50, hero_heal=130, radius=200,
                  desc='Soigne le héros et les alliés proches. +30 % de soin par niveau.'),
         ],
         ultimate=dict(kind='bless', name='Vague funèbre', short='Funèbre', icon='em_undead', cd=60.0, maxlv=1, dur=10.0,
                       radius=380, heal=0.30,
                       desc="Soigne 30 % de la vie de l'armée proche et réduit de près de moitié les dégâts qu'elle subit pendant 10 s.")),
]


def hero_available(fac):
    return fac in HEROES


HERO_COUNT = 3


# --------------------------------------------------------------------------- entites
class Base:
    is_base = True
    hero = False
    kind = 'base'

    def __init__(self, team):
        self.team = team
        self.x = BASE_X[team]
        self.hp = self.maxhp = BASE_HP
        self.r = BASE_R
        self.armor = BASE_ARMOR
        self.cd_t = 0.0
        self.flash = 0.0
        self.atk_t = 0.0
        self.buff = {}
        self.killer = None
        self.y = 0.0


class Unit:
    is_base = False
    hero = False

    def __init__(self, uid, team, kind, st, x, lane):
        self.uid = uid
        self.team = team
        self.kind = kind
        self.st = st
        self.x = x
        self.lane = lane
        self.y = float(lane - 2)
        self.hp = self.maxhp = float(st['hp'])
        self.r = st['r']
        self.armor = st['armor']
        self.cd_t = 0.0
        self.buff = {}
        self.face = 1 if team == 0 else -1
        self.moving = False
        self.idx = 0
        self.flash = 0.0
        self.atk_t = 0.0
        self.killer = None


class Mob(Unit):
    neutral = True

    def __init__(self, uid, kind, camp, x, y):
        st = dict(MOBS[kind], cost=0, time=0)
        Unit.__init__(self, uid, 2, kind, st, x, 2)
        self.y = y
        self.camp = camp
        self.home_x, self.home_y = x, y
        self.icon = st['icon']
        self.face = -1


class Hero(Unit):
    hero = True

    def __init__(self, uid, team, fac, idx=0):
        d = HEROES[fac][idx]
        st = dict(label=d['name'], hp=d['hp'], speed=d['speed'], dmg=d['dmg'], rng=d['rng'], cd=d['cd'],
                  armor=d['armor'], r=d['r'], cost=0, time=0)
        Unit.__init__(self, uid, team, 'hero', st, BASE_X[team] + (1 if team == 0 else -1) * (BASE_R + 70), 2)
        self.fac = fac
        self.hero_idx = idx          # (idx est deja pris : rang dans l'index spatial)
        self.name = d['name']
        self.icon_kind = d['icon']
        self.scale = d['scale']
        self.base_hp = float(d['hp'])
        self.base_dmg = float(d['dmg'])
        self.base_speed = float(d['speed'])
        self.items = [None] * INV_SLOTS
        self.level = 1
        self.xp = 0
        self.points = 1
        self.spells = ([dict(s, cdt=0.0, lv=0, ult=False) for s in d['spells']]
                       + [dict(d['ultimate'], cdt=0.0, lv=0, ult=True)])
        self.dead = False
        self.dead_t = 0.0
        self.inp_move = 0.0
        self.inp_atk = False
        self.inp_my = 0.0
        self.invuln = 0.0
        self.tgt = None
        self.tgt_in = False
        self.creeping = True
        self.fleeing = False
        self.y = 0.0


def hero_xp_frac(h):
    if h.level >= HERO_MAXLV:
        return 1.0
    a, b = XP_TOTAL[h.level - 1], XP_TOTAL[h.level]
    return (h.xp - a) / float(b - a)


class Side:
    def __init__(self, team):
        self.team = team
        self.gold = GOLD_START
        self.queue = []
        self.prod_t = 0.0
        self.stance = 'advance'


def mult(e, key):
    m = 1.0
    for b in e.buff:
        m *= BUFFS[b].get(key, 1.0)
    return m


# --------------------------------------------------------------------------- partie
class Game:
    def __init__(self, fac0='kingdom', fac1='horde', diff=1, seed=None, ai0=False, hero0=0, hero1=None):
        if not (hero_available(fac0) and hero_available(fac1)):
            raise ValueError('héros indisponible pour cette faction')
        self.rng = random.Random(seed)
        self.facs = (fac0, fac1)
        self.stats = (make_stats(fac0), make_stats(fac1))
        self.bases = (Base(0), Base(1))
        self.side = [Side(0), Side(1)]
        self.units = []
        self.uid = 0
        if hero1 is None:
            hero1 = self.rng.randrange(HERO_COUNT)
        self.heroes = [Hero(self._nid(), 0, fac0, hero0), Hero(self._nid(), 1, fac1, hero1)]
        self.hero_ai = [bool(ai0), True]
        self.income_mult = ((1.3, 0.5), (1.0, 0.78), (1.0, 0.92))[diff]
        self.xp_mult = ((1.0, 0.5), (1.0, 0.65), (1.0, 0.8))[diff]      # l'heros adverse monte moins vite en Facile
        self.ai = [AI(self, 0, diff) if ai0 else None, AI(self, 1, diff)]
        self.fx = []
        self.time = 0.0
        self.acc = 0.0
        self.winner = None
        self._ents = [[], []]
        self._xs = [[], []]
        self.kills = [0, 0]
        self.mobs = []
        self.camps = []
        for c in CAMPS:
            camp = dict(x=c['x'], tier=c['tier'], kinds=c['mobs'], mobs=[], aggro=False, cleared=False, respawn=0.0)
            self.camps.append(camp)
            self._spawn_camp(camp)
        p = (0.6, 0.75, 0.88)[diff]                      # puissance du heros adverse
        h1 = self.heroes[1]
        h1.base_hp *= p
        h1.base_dmg *= p
        h1.maxhp = h1.hp = h1.base_hp
        h1.st['dmg'] = h1.base_dmg
        self.side[1].gold = (110.0, 190.0, 250.0)[diff]
        if diff == 0:
            self.bases[1].hp = self.bases[1].maxhp = 3000.0

    def _nid(self):
        self.uid += 1
        return self.uid

    # ------------------------------------------------------------------ ordres (appeles par l'interface)
    def pop(self, t):
        return sum(1 for u in self.units if u.team == t) + len(self.side[t].queue)

    def queue_unit(self, t, kind, n=1):
        """Met n unites en file (autant que l'or et la population le permettent). Retourne le nombre mis en file."""
        s = self.side[t]
        cost = self.stats[t][kind]['cost']
        done = 0
        for _ in range(n):
            if (self.winner is not None or len(s.queue) >= QUEUE_MAX or s.gold < cost
                    or self.pop(t) >= POP_MAX):
                break
            s.gold -= cost
            s.queue.append(kind)
            done += 1
        return done

    def set_stance(self, t, stance):
        if stance in STANCES:
            self.side[t].stance = stance

    def set_input(self, t, move, attack, my=0.0):
        h = self.heroes[t]
        h.inp_my = max(-1.0, min(1.0, my))
        h.inp_move = max(-1.0, min(1.0, move))
        h.inp_atk = bool(attack)

    def can_learn(self, t, idx):
        h = self.heroes[t]
        if idx >= len(h.spells):
            return False
        sp = h.spells[idx]
        need = ULT_LEVEL if sp['ult'] else 2 * sp['lv'] + 1
        return h.points > 0 and sp['lv'] < sp['maxlv'] and h.level >= need

    def learn(self, t, idx):
        if not self.can_learn(t, idx):
            return False
        h = self.heroes[t]
        h.spells[idx]['lv'] += 1
        h.points -= 1
        self.fx.append(('snd', 'sfx_click'))
        return True

    def _auto_learn(self, h):
        while h.points > 0:
            opts = [i for i in range(len(h.spells)) if self.can_learn(h.team, i)]
            if not opts:
                return
            ult = [i for i in opts if h.spells[i]['ult']]
            self.learn(h.team, ult[0] if ult else min(opts, key=lambda i: (h.spells[i]['lv'], i)))

    def _recalc(self, h, heal=False):
        lv = h.level
        new_max = (h.base_hp * (1 + HERO_HP_LVL * (lv - 1))) * (1.25 if 'amulet' in h.items else 1.0)
        delta = new_max - h.maxhp
        h.maxhp = new_max
        h.st['dmg'] = h.base_dmg * (1 + HERO_DMG_LVL * (lv - 1)) * (1.2 if 'ring' in h.items else 1.0)
        h.st['speed'] = h.base_speed * (1.15 if 'boots' in h.items else 1.0)
        if not h.dead:
            h.hp = min(h.maxhp, h.hp + max(0.0, delta) + (0.15 * h.maxhp if heal else 0.0))

    def _apply_level(self, h):
        self._recalc(h, heal=True)

    # ------------------------------------------------------------------ objets et boutique
    def near_shop(self, t):
        h = self.heroes[t]
        return (not h.dead) and abs(h.x - BASE_X[t]) <= SHOP_R

    def _give_item(self, h, key):
        it = ITEMS[key]
        if not it['use'] and key in h.items:
            return False
        if None not in h.items:
            return False
        h.items[h.items.index(None)] = key
        if not it['use']:
            self._recalc(h)
        return True

    def can_buy(self, t, key):
        h = self.heroes[t]
        it = ITEMS[key]
        if not self.near_shop(t) or self.side[t].gold < it['cost'] or None not in h.items:
            return False
        return it['use'] or key not in h.items

    def buy(self, t, key):
        if self.winner is not None or not self.can_buy(t, key):
            return False
        self.side[t].gold -= ITEMS[key]['cost']
        self._give_item(self.heroes[t], key)
        self.fx.append(('snd', 'sfx_click'))
        return True

    def use_item(self, t, slot):
        h = self.heroes[t]
        if self.winner is not None or h.dead or slot >= len(h.items):
            return False
        key = h.items[slot]
        if key is None or not ITEMS[key]['use']:
            return False
        if key == 'potion':
            h.hp = min(h.maxhp, h.hp + 0.4 * h.maxhp)
            self.fx.append(('ring', h.x, 60, t, 'heal'))
            self.fx.append(('snd', 'sfx_heal'))
        elif key == 'horn':
            for a in self._allies(h):
                if abs(a.x - h.x) <= 350:
                    a.buff['horn'] = 10.0
            self.fx.append(('ring', h.x, 350, t, 'buff'))
            self.fx.append(('snd', 'sfx_ability'))
        h.items[slot] = None
        self.fx.append(('cast', h.x, ITEMS[key]['name'], t))
        return True

    def _award_item(self, t, tier):
        h = self.heroes[t]
        table = ITEM_DROPS[tier]
        r = self.rng.random() * sum(w for _, w in table)
        key = table[-1][0]
        for k, w in table:
            r -= w
            if r <= 0:
                key = k
                break
        if self._give_item(h, key):
            self.fx.append(('cast', h.x, 'Trouvé : ' + ITEMS[key]['name'], t))
        else:
            g = int(ITEMS[key]['cost'] * 0.5)
            self.side[t].gold += g
            self.fx.append(('cast', h.x, '+%d or' % g, t))

    def _ai_shop(self, h):
        for key in ('ring', 'amulet', 'boots', 'potion'):
            if self.side[h.team].gold >= ITEMS[key]['cost'] + 120 and self.can_buy(h.team, key):
                self.buy(h.team, key)
                return

    # ------------------------------------------------------------------ camps neutres
    def _spawn_camp(self, camp):
        camp['mobs'] = []
        camp['aggro'] = False
        camp['cleared'] = False
        n = len(camp['kinds'])
        for i, kind in enumerate(camp['kinds']):
            x = camp['x'] + (i - (n - 1) / 2.0) * 38.0
            y = CAMP_Y + (0.35 if i % 2 else -0.35)
            m = Mob(self._nid(), kind, camp, x, y)
            camp['mobs'].append(m)
            self.mobs.append(m)

    def _dist2d(self, a, b):
        return (((a.x - b.x) ** 2) + ((a.y - b.y) * 20.0) ** 2) ** 0.5

    def _act_camps(self, dt):
        for camp in self.camps:
            mobs = [m for m in camp['mobs'] if m.hp > 0]
            if not mobs:
                if camp['cleared']:
                    camp['respawn'] -= dt
                    if camp['respawn'] <= 0:
                        self._spawn_camp(camp)
                continue
            heroes = [h for h in self.heroes if not h.dead]
            if not camp['aggro']:
                if any(m.hp < m.maxhp for m in mobs) or any(self._dist2d(m, h) <= CAMP_AGGRO for m in mobs for h in heroes):
                    camp['aggro'] = True
            cand = []
            if camp['aggro']:
                cand = [h for h in heroes if abs(h.x - camp['x']) <= CAMP_LEASH]
                cand += [u for u in self.units if u.hp > 0 and abs(u.x - camp['x']) <= CAMP_LEASH]
                if not cand:
                    camp['aggro'] = False
            for m in mobs:
                tgt = None
                if cand:
                    tgt = min(cand, key=lambda f: abs(f.x - m.x) - f.r + (abs(f.y - m.y) * DEPTH_K if f.hero else 0.0))
                self._act_mob(m, tgt, dt)

    def _act_mob(self, m, tgt, dt):
        self._tick(m, dt)
        st = m.st
        if tgt is None:
            dx, dy = m.home_x - m.x, m.home_y - m.y
            if abs(dx) > 3 or abs(dy) > 0.05:
                m.x += max(-st['speed'] * dt, min(st['speed'] * dt, dx))
                m.y += max(-SIDESTEP * dt, min(SIDESTEP * dt, dy))
                m.moving = True
            else:
                m.moving = False
                m.hp = min(m.maxhp, m.hp + 30.0 * dt)
            return
        d = abs(tgt.x - m.x) - tgt.r - m.r + (abs(tgt.y - m.y) * DEPTH_K if tgt.hero else 0.0)
        m.face = 1 if tgt.x >= m.x else -1
        if d <= st['rng']:
            m.moving = False
            if m.cd_t <= 0:
                m.cd_t = st['cd']
                m.atk_t = 0.18
                self._hurt(tgt, st['dmg'], 2, scale=HERO_ATK_SCALE if tgt.hero else DMG_SCALE)
                self.fx.append(('hit', tgt.x, 2, tgt.y))
                self.fx.append(('snd', 'sfx_hit'))
        else:
            m.moving = True
            m.x += (1 if tgt.x > m.x else -1) * min(abs(tgt.x - m.x), st['speed'] * dt)
            if tgt.hero:
                m.y += max(-SIDESTEP * dt, min(SIDESTEP * dt, tgt.y - m.y))

    def _give_xp(self, t, x, amount):
        h = self.heroes[t]
        if h.dead or abs(h.x - x) > XP_RANGE:
            return
        h.xp += amount * self.xp_mult[t]
        while h.level < HERO_MAXLV and h.xp >= XP_TOTAL[h.level]:
            h.level += 1
            h.points += 1
            self._apply_level(h)
            self.fx.append(('cast', h.x, 'Niveau %d !' % h.level, t))
            self.fx.append(('ring', h.x, 90, t, 'heal'))
            self.fx.append(('snd', 'sfx_ability'))

    def _buff(self, a, kind, lv, dur):
        for q in (1, 2, 3):
            a.buff.pop('%s%d' % (kind, q), None)
        a.buff['%s%d' % (kind, lv)] = dur

    def _spell_target(self, h, rng):
        best, bd = None, 1e9
        for o in self._foes(h):
            d = abs(o.x - h.x) - o.r
            if d <= rng and abs(o.y - h.y) <= DEPTH_REACH and d < bd:
                best, bd = o, d
        return best

    def cast(self, t, idx):
        h = self.heroes[t]
        if self.winner is not None or h.dead or idx >= len(h.spells):
            return False
        sp = h.spells[idx]
        if sp['lv'] <= 0 or sp['cdt'] > 0:
            return False
        lv = sp['lv']
        f = 1.0 + 0.3 * (lv - 1)
        k = sp['kind']
        dr = h.face
        foes = self._foes(h)
        if k == 'cleave':
            dm = sp['dmg'] * f * mult(h, 'dmg')
            for o in foes:
                if -20 <= (o.x - h.x) * dr <= sp['reach'] + o.r and abs(o.y - h.y) <= DEPTH_REACH:
                    self._hurt(o, dm, t, armor=False, by_hero=True)
            self.fx.append(('ring', h.x + dr * sp['reach'] * 0.5, sp['reach'] * 0.6, t, 'hit'))
        elif k == 'whirl':
            dm = sp['dmg'] * f * mult(h, 'dmg')
            for o in foes:
                if abs(o.x - h.x) <= sp['radius'] + o.r and abs(o.y - h.y) <= DEPTH_REACH:
                    self._hurt(o, dm, t, armor=False, by_hero=True)
            self.fx.append(('ring', h.x, sp['radius'], t, 'hit'))
        elif k in ('valor', 'warcry'):
            for a in self._allies(h):
                if abs(a.x - h.x) <= sp['radius']:
                    self._buff(a, k, lv, sp['dur'])
            self.fx.append(('ring', h.x, sp['radius'], t, 'buff'))
        elif k == 'heal':
            for a in self._allies(h):
                if abs(a.x - h.x) <= sp['radius']:
                    a.hp = min(a.maxhp, a.hp + (sp['hero_heal'] if a.hero else sp['heal']) * f)
            self.fx.append(('ring', h.x, sp['radius'], t, 'heal'))
            self.fx.append(('snd', 'sfx_heal'))
        elif k == 'rage':
            self._buff(h, 'rage', lv, sp['dur'])
            h.hp = min(h.maxhp, h.hp + sp['heal'] * f)
            self.fx.append(('ring', h.x, 60, t, 'buff'))
        elif k == 'snipe':
            tg = self._spell_target(h, sp['range'])
            if tg is None:
                return False
            self._hurt(tg, sp['dmg'] * f * mult(h, 'dmg'), t, armor=False, by_hero=True)
            self.fx.append(('proj', h.x, tg.x, t, 'archer'))
            self.fx.append(('ring', tg.x, 40, t, 'hit'))
        elif k == 'chain':
            cands = sorted([o for o in foes if abs(o.x - h.x) - o.r <= sp['range'] and abs(o.y - h.y) <= DEPTH_REACH],
                           key=lambda o: abs(o.x - h.x))
            if not cands:
                return False
            px, py = h.x, h.y
            for o in cands[:2 + lv]:
                self._hurt(o, sp['dmg'] * f * mult(h, 'dmg'), t, armor=False, by_hero=True)
                self.fx.append(('zap', px, py, o.x, o.y))
                px, py = o.x, o.y
        elif k == 'slowfield':
            cx = h.x + dr * sp['offset']
            for o in foes:
                if abs(o.x - cx) <= sp['radius'] + o.r:
                    self._buff(o, 'slow', lv, sp['dur'])
            self.fx.append(('ring', cx, sp['radius'], t, 'buff'))
        elif k == 'ward':
            for a in self._allies(h):
                if abs(a.x - h.x) <= sp['radius']:
                    self._buff(a, 'ward', lv, sp['dur'])
            self.fx.append(('ring', h.x, sp['radius'], t, 'heal'))
        elif k == 'barrage':
            cx = h.x + dr * sp['offset']
            dm = sp['dmg'] * mult(h, 'dmg')
            for o in foes:
                if abs(o.x - cx) <= sp['radius'] + o.r and abs(o.y - h.y) <= DEPTH_REACH:
                    self._hurt(o, dm, t, armor=False, by_hero=True)
            self.fx.append(('ring', cx, sp['radius'], t, 'hit'))
            self.fx.append(('ring', cx, sp['radius'] * 0.6, t, 'hit'))
        elif k == 'bless':
            for a in self._allies(h):
                if abs(a.x - h.x) <= sp['radius']:
                    a.hp = min(a.maxhp, a.hp + a.maxhp * sp['heal'])
                    a.buff['bless'] = sp['dur']
            self.fx.append(('ring', h.x, sp['radius'], t, 'heal'))
            self.fx.append(('snd', 'sfx_heal'))
        elif k == 'fury':
            for a in self._allies(h):
                if abs(a.x - h.x) <= sp['radius']:
                    a.buff['fury'] = sp['dur']
            self.fx.append(('ring', h.x, sp['radius'], t, 'buff'))
        sp['cdt'] = sp['cd']
        self.fx.append(('cast', h.x, sp['name'], t))
        self.fx.append(('snd', 'sfx_ability'))
        return True

    # ------------------------------------------------------------------ boucle
    def update(self, dt):
        if self.winner is not None:
            return
        self.acc += min(dt, 0.25) * TIME_SCALE
        n = 0
        while self.acc >= STEP and n < 8:
            self.acc -= STEP
            n += 1
            self._step(STEP)
            if self.winner is not None:
                break

    def pop_fx(self):
        f, self.fx = self.fx, []
        return f

    def _step(self, dt):
        self.time += dt
        for t in (0, 1):
            self.side[t].gold += INCOME * self.income_mult[t] * dt
            self._produce(t, dt)
        self._index()
        for ai in self.ai:
            if ai:
                ai.update(dt)
        for u in list(self.units):
            if u.hp > 0:
                self._act_unit(u, dt)
        for h in self.heroes:
            self._act_hero(h, dt)
        self._act_camps(dt)
        for b in self.bases:
            self._act_base(b, dt)
        if self.time > SUDDEN_T:
            wear = (2.0 + (self.time - SUDDEN_T) / 60.0 * 2.0) * dt
            for b in self.bases:
                b.hp -= wear
        self._cleanup()

    # ------------------------------------------------------------------ production
    def _produce(self, t, dt):
        s = self.side[t]
        if not s.queue:
            s.prod_t = 0.0
            return
        kind = s.queue[0]
        s.prod_t += dt
        if s.prod_t >= self.stats[t][kind]['time']:
            s.prod_t = 0.0
            s.queue.pop(0)
            dr = 1 if t == 0 else -1
            uid = self._nid()
            x = BASE_X[t] + dr * (BASE_R + 25) + self.rng.uniform(-3, 3)
            self.units.append(Unit(uid, t, kind, self.stats[t][kind], x, uid % LANES))
            self.fx.append(('snd', 'sfx_build') if t == 0 else ('none',))

    # ------------------------------------------------------------------ index spatial
    def _index(self):
        for t in (0, 1):
            ents = [u for u in self.units if u.team == t and u.hp > 0]
            h = self.heroes[t]
            if not h.dead and h.hp > 0:
                ents.append(h)
            ents.sort(key=lambda e: e.x)
            self._ents[t] = ents
            self._xs[t] = [e.x for e in ents]
            for i, e in enumerate(ents):
                e.idx = i

    def _nearest(self, e):  # noqa: C901
        """Cible la plus interessante (unite, heros ou base) et sa distance reelle de bord a bord.
        Pour les unites, le heros adverse compte comme plus loin qu'il n'est (HERO_AGGRO) : une unite
        presque aussi proche attire donc l'attention en premier."""
        t = 1 - e.team
        best = self.bases[t]
        bd = abs(best.x - e.x) - best.r - e.r
        bs = bd
        ents = self._ents[t]
        if ents:
            i = bisect_left(self._xs[t], e.x)
            w = 4 if e.hero else 2
            for j in range(max(0, i - w), min(len(ents), i + w)):
                o = ents[j]
                if o.hp <= 0:
                    continue
                d = abs(o.x - e.x) - o.r - e.r
                if o.hero or e.hero:
                    d += abs(o.y - e.y) * DEPTH_K
                sc = d + (HERO_AGGRO if (o.hero and not e.hero) else 0.0)
                if sc < bs:
                    best, bd, bs = o, d, sc
        if self.mobs and not e.is_base and (e.creeping if e.hero else True):
            for o in self.mobs:
                if o.hp <= 0 or (not e.hero and not o.camp['aggro']):
                    continue
                d = abs(o.x - e.x) - o.r - e.r
                if e.hero:
                    d += abs(o.y - e.y) * DEPTH_K
                sc = d + (MOB_PRIORITY if e.hero else 0.0)
                if sc < bs:
                    best, bd, bs = o, d, sc
        return best, bd

    def _foes(self, e):
        foes = [o for o in self._ents[1 - e.team] if o.hp > 0]
        if e.hero:
            foes += [m for m in self.mobs if m.hp > 0]
        return foes

    def _allies(self, e):
        return [o for o in self._ents[e.team] if o.hp > 0]

    def _blocker(self, u, dr):
        """Allie qui barre la route (meme profondeur, trop proche devant), ou None."""
        L = self._ents[u.team]
        j = u.idx + dr
        n = 0
        while 0 <= j < len(L) and n < 8:
            a = L[j]
            j += dr
            n += 1
            if a is u or a.hero or a.hp <= 0:
                continue
            if u.st['rng'] <= 60 < a.st['rng']:     # un tireur ne barre pas la route d'une unite au corps a corps
                continue
            gap = (a.x - u.x) * dr
            if gap < 0 or (gap == 0 and a.uid > u.uid):
                continue
            if gap > 40:
                break
            if abs(a.y - u.y) < 0.9 and gap < (a.r + u.r) * 0.9:
                return a
        return None

    # ------------------------------------------------------------------ combat
    def _hurt(self, target, dmg, team, armor=True, scale=1.0, by_hero=False):
        if getattr(target, 'invuln', 0) > 0:
            return
        if armor:
            dmg = max(1.0, dmg - target.armor)
        dmg *= scale * mult(target, 'taken')
        target.hp -= dmg
        if by_hero or target.hero:
            self.fx.append(('dmg', target.x, target.y, int(round(dmg)), target.team, bool(target.hero)))
        target.flash = 0.12
        target.killer = team

    def _attack(self, a, tgt):
        st = a.st
        a.cd_t = st['cd'] / mult(a, 'aspd')
        a.atk_t = 0.18
        dm = st['dmg'] * mult(a, 'dmg')
        if tgt.is_base:
            dm *= st.get('bmult', BUILD_MULT.get(a.kind, 1.0)) * BASE_DMG_MULT
        else:
            dm *= BONUS.get((a.kind, tgt.kind), 1.0)
        self._hurt(tgt, dm, a.team, scale=HERO_ATK_SCALE if a.hero else DMG_SCALE, by_hero=a.hero)
        if st['rng'] > 60:
            self.fx.append(('proj', a.x, tgt.x, a.team, a.kind))
            self.fx.append(('snd', 'sfx_arrow'))
        else:
            self.fx.append(('hit', tgt.x, a.team, tgt.y))
            self.fx.append(('snd', 'sfx_hit'))
        sp = st.get('splash')
        if sp and not tgt.is_base:
            for o in self._foes(a):
                if o is not tgt and abs(o.x - tgt.x) <= sp:
                    self._hurt(o, dm * 0.6, a.team, scale=DMG_SCALE)

    def _tick(self, e, dt):
        e.cd_t -= dt
        if e.flash > 0:
            e.flash -= dt
        if e.atk_t > 0:
            e.atk_t -= dt
        if getattr(e, 'invuln', 0) > 0:
            e.invuln -= dt
        if e.buff:
            for k in list(e.buff):
                e.buff[k] -= dt
                if e.buff[k] <= 0:
                    del e.buff[k]

    def _act_unit(self, u, dt):
        st = u.st
        t = u.team
        self._tick(u, dt)
        if st.get('regen'):
            u.hp = min(u.maxhp, u.hp + st['regen'] * dt)
        u.moving = False
        stance = self.side[t].stance
        dr = 1 if t == 0 else -1
        base_x = BASE_X[t]
        tgt, d = self._nearest(u)
        fight = True
        chase = False
        if stance == 'advance':
            want, chase = tgt.x, True
        elif stance == 'hold' or (stance == 'retreat' and abs(u.x - base_x) <= 200):
            rally = base_x + dr * (RALLY if stance == 'hold' else 110)
            if d <= 90:
                want, chase = tgt.x, True
            else:
                want = rally
        elif stance == 'retreat':
            want, fight = base_x + dr * 110, False
        else:  # follow
            h = self.heroes[t]
            if h.dead:
                want = base_x + dr * RALLY
            elif d <= 280 and abs(tgt.x - h.x) <= 450:
                want, chase = tgt.x, True
            elif st['rng'] > 60:                    # tireurs et engins de siege : derriere le heros
                want = h.x - dr * (45 + (u.uid % 5) * 20)
            else:                                   # corps a corps : en avant du heros, pour tenir la ligne
                want = h.x + dr * (45 + (u.uid % 5) * 20)
        if fight and d <= st['rng']:
            u.face = 1 if tgt.x >= u.x else -1
            if u.cd_t <= 0:
                self._attack(u, tgt)
            if chase:
                return
        dx = want - u.x
        if abs(dx) < 4:
            return
        mv = 1 if dx > 0 else -1
        blk = self._blocker(u, mv)
        if blk is not None:
            if not blk.moving:          # allie immobile (archer qui tire...) : on le contourne
                side = 1.0 if u.y >= blk.y else -1.0
                if abs(u.y + side * 0.5) > UNIT_YMAX:
                    side = -side
                u.y = max(-UNIT_YMAX, min(UNIT_YMAX, u.y + side * SIDESTEP * dt))
                u.moving = True
            return
        step = min(abs(dx), st['speed'] * mult(u, 'speed') * dt)
        u.x = max(20.0, min(LENGTH - 20.0, u.x + mv * step))
        if not (fight and d <= st['rng']):
            u.face = mv
        u.moving = True

    # ------------------------------------------------------------------ heros
    def _hero_move(self, h, mv, dt):
        """Le heros traverse les unites ennemies (ralenti au contact) : on ne peut pas l'enfermer.
        Seule une base ennemie est solide."""
        tgt, d = self._nearest(h)
        slow = 1.0
        if d <= 2 and (tgt.x - h.x) * mv > 0:
            if tgt.is_base:
                return
            slow = HERO_CONTACT_SLOW
        h.x = max(20.0, min(LENGTH - 20.0, h.x + mv * h.st['speed'] * mult(h, 'speed') * slow * dt))
        h.face = mv
        h.moving = True

    def _act_hero(self, h, dt):
        for sp in h.spells:
            if sp['cdt'] > 0:
                sp['cdt'] -= dt
        t = h.team
        if h.dead:
            h.dead_t -= dt
            if h.dead_t <= 0:
                s = self.side[t]
                if s.gold >= HERO_REVIVE_COST:
                    s.gold -= HERO_REVIVE_COST
                    h.dead = False
                    h.hp = h.maxhp
                    h.buff = {}
                    h.x = BASE_X[t] - (1 if t == 0 else -1) * 30
                    h.invuln = HERO_REVIVE_SAFE
                    self.fx.append(('ring', h.x, 70, t, 'heal'))
                else:
                    h.dead_t = 0.0
            return
        self._tick(h, dt)
        h.moving = False
        h.hp = min(h.maxhp, h.hp + (7.0 if abs(h.x - BASE_X[t]) < 220 else 1.2) * dt)
        h.creeping = (not self.hero_ai[t]) or self._creep_target(h) is not None
        tgt, d = self._nearest(h)
        h.tgt = None if tgt.is_base else tgt
        h.tgt_in = d <= h.st['rng']
        if self.hero_ai[t]:
            self._auto_learn(h)
            if self.near_shop(t):
                self._ai_shop(h)
            self._hero_ai(h, tgt, d, dt)
        else:
            mv = h.inp_move
            if abs(h.inp_my) > 0.05:
                h.y = max(HERO_YMIN, min(HERO_YMAX, h.y + h.inp_my * HERO_VY * dt))
                h.moving = True
            if abs(mv) > 0.05:
                self._hero_move(h, 1 if mv > 0 else -1, dt * abs(mv))
            if (h.inp_atk or abs(mv) <= 0.05) and d <= h.st['rng']:
                if abs(mv) <= 0.05:
                    h.face = 1 if tgt.x >= h.x else -1
                if h.cd_t <= 0:
                    self._attack(h, tgt)

    def _hero_ai(self, h, tgt, d, dt):
        t = h.team
        dr = 1 if t == 0 else -1
        rng = h.st['rng']
        if h.hp < h.maxhp * 0.3:
            h.fleeing = True
        elif h.hp > h.maxhp * 0.65:
            h.fleeing = False
        flee = h.fleeing and abs(h.x - BASE_X[t]) > 150
        if h.fleeing and not flee:
            pass
        elif flee:
            self._hero_move(h, -dr, dt)
        else:
            army = [e for e in self._ents[t] if not e.hero]
            if army:
                front = max(e.x for e in army) if t == 0 else min(e.x for e in army)
            else:
                front = BASE_X[t] + dr * 200
            creep = self._creep_target(h)
            if d <= rng:
                goal = None
            elif d <= 240 and not tgt.is_base:
                goal = tgt.x
            elif creep is not None:
                goal = creep.x
            else:
                goal = front - dr * 40
            if goal is not None and abs(goal - h.x) > 10:
                self._hero_move(h, 1 if goal > h.x else -1, dt)
        goal_y = 0.0 if tgt.is_base else tgt.y
        if not flee and not h.fleeing:
            cr = self._creep_target(h)
            if cr is not None and (tgt.is_base or d > 240):
                goal_y = cr.y - 0.4
        h.y += max(-HERO_VY * dt, min(HERO_VY * dt, goal_y - h.y))
        if d <= rng:
            h.face = 1 if tgt.x >= h.x else -1
            if h.cd_t <= 0:
                self._attack(h, tgt)
        self._hero_spells(h)

    def _creep_target(self, h):
        """Creature a aller chasser quand l'armee se regroupe (heros adverse en exploration)."""
        t = h.team
        if self.side[t].stance != 'hold' or h.hp < 0.7 * h.maxhp:
            return None
        if any(abs(o.x - h.x) <= 500 for o in self._ents[1 - t] if o.hp > 0):
            return None
        camps = [c for c in self.camps if any(m.hp > 0 for m in c['mobs'])
                 and (c['tier'] == 1 or h.level >= 4) and abs(c['x'] - BASE_X[t]) <= 1000]
        if not camps:
            return None
        c = min(camps, key=lambda c: abs(c['x'] - BASE_X[t]))
        return min((m for m in c['mobs'] if m.hp > 0), key=lambda m: abs(m.x - h.x))

    def _hero_spells(self, h):
        foes = self._foes(h)
        allies = self._allies(h)
        for i, sp in enumerate(h.spells):
            if sp['cdt'] > 0 or sp['lv'] <= 0:
                continue
            k = sp['kind']
            go = False
            if k == 'cleave':
                go = any(0 <= (o.x - h.x) * h.face <= sp['reach'] and abs(o.y - h.y) <= DEPTH_REACH for o in foes)
            elif k == 'whirl':
                go = sum(1 for o in foes if abs(o.x - h.x) <= sp['radius'] and abs(o.y - h.y) <= DEPTH_REACH) >= 2
            elif k in ('valor', 'warcry'):
                go = (sum(1 for a in allies if abs(a.x - h.x) <= sp['radius']) >= 3
                      and sum(1 for o in foes if abs(o.x - h.x) <= 350) >= 2)
            elif k == 'heal':
                hurt = sum(1 for a in allies if abs(a.x - h.x) <= sp['radius'] and a.hp < a.maxhp * 0.6)
                go = hurt >= 2 or (h.hp < h.maxhp * 0.5 and any(abs(o.x - h.x) <= 200 for o in foes))
            elif k == 'rage':
                go = any(abs(o.x - h.x) <= 120 for o in foes)
            elif k == 'snipe':
                go = self._spell_target(h, sp['range']) is not None
            elif k == 'chain':
                go = sum(1 for o in foes if abs(o.x - h.x) - o.r <= sp['range'] and abs(o.y - h.y) <= DEPTH_REACH) >= 2
            elif k == 'slowfield':
                cx = h.x + h.face * sp['offset']
                go = sum(1 for o in foes if abs(o.x - cx) <= sp['radius']) >= 3
            elif k == 'ward':
                go = (sum(1 for a in allies if abs(a.x - h.x) <= sp['radius']) >= 3
                      and sum(1 for o in foes if abs(o.x - h.x) <= 350) >= 2)
            elif k == 'barrage':
                cx = h.x + h.face * sp['offset']
                go = sum(1 for o in foes if abs(o.x - cx) <= sp['radius']) >= 4
            elif k in ('bless', 'fury'):
                near = sum(1 for a in allies if abs(a.x - h.x) <= sp['radius'])
                fo = sum(1 for o in foes if abs(o.x - h.x) <= 400)
                go = (near >= 4 and fo >= 3) or (k == 'bless' and h.hp < h.maxhp * 0.4 and fo >= 1)
            if go:
                self.cast(h.team, i)

    # ------------------------------------------------------------------ bases
    def _act_base(self, b, dt):
        self._tick(b, dt)
        if b.cd_t > 0:
            return
        tgt, d = self._nearest(b)
        if not tgt.is_base and d <= BASE_RNG:
            b.cd_t = 1.3
            self._hurt(tgt, BASE_DMG, b.team, scale=DMG_SCALE)
            self.fx.append(('proj', b.x, tgt.x, b.team, 'archer'))

    # ------------------------------------------------------------------ fin de pas
    def _cleanup(self):
        for u in self.units:
            if u.hp <= 0:
                self.fx.append(('death', u.x, u.team, u.kind))
                self.fx.append(('snd', 'sfx_death'))
                if u.killer in (0, 1) and u.killer != u.team:
                    self.side[u.killer].gold += u.st['cost'] * BOUNTY
                    self.kills[u.killer] += 1
                    self._give_xp(u.killer, u.x, XP_UNIT[u.kind])
        self.units = [u for u in self.units if u.hp > 0]
        for m in self.mobs:
            if m.hp <= 0:
                self.fx.append(('death', m.x, 2, m.kind))
                self.fx.append(('snd', 'sfx_death'))
                k = m.killer
                if k in (0, 1):
                    self.side[k].gold += m.st['gold']
                    self._give_xp(k, m.x, m.st['xp'])
                camp = m.camp
                if not any(o.hp > 0 and o is not m for o in camp['mobs']) and not camp['cleared']:
                    camp['cleared'] = True
                    camp['respawn'] = CAMP_RESPAWN
                    if k in (0, 1):
                        self._award_item(k, camp['tier'])
        self.mobs = [m for m in self.mobs if m.hp > 0]
        for h in self.heroes:
            if h.hp <= 0 and not h.dead:
                h.dead = True
                h.dead_t = HERO_REVIVE_T
                h.hp = 0
                self.fx.append(('death', h.x, h.team, 'hero'))
                self.fx.append(('snd', 'sfx_death'))
                if h.killer in (0, 1) and h.killer != h.team:
                    self.side[h.killer].gold += HERO_BOUNTY
                    self._give_xp(h.killer, h.x, XP_HERO)
        for b in self.bases:
            if b.hp <= 0 and self.winner is None:
                self.winner = 1 - b.team
                self.fx.append(('end', self.winner))


# --------------------------------------------------------------------------- IA (adversaire, et joueur automatique pour les tests)
AI_THINK = (2.4, 1.3, 0.8)
AI_WAVE = (12, 10, 9)       # taille de l'armee adverse avant de partir a l'attaque


class AI:
    def __init__(self, game, team, diff=1):
        self.g = game
        self.t = team
        self.think = AI_THINK[diff]
        self.wave = AI_WAVE[diff]
        self.timer = 1.0
        self.diff = diff
        game.side[team].stance = 'hold'

    def update(self, dt):
        self.timer -= dt
        if self.timer > 0:
            return
        g, t = self.g, self.t
        self.timer = (0.7 + g.rng.random() * 0.6) * self.think
        s = g.side[t]
        mine = [u for u in g.units if u.team == t]
        enemy = [u for u in g.units if u.team != t]
        if len(s.queue) < 2 and g.pop(t) < POP_MAX:
            kind = self._pick(enemy)
            if s.gold >= g.stats[t][kind]['cost']:
                g.queue_unit(t, kind)
        n, m = len(mine), len(enemy)
        if s.stance == 'advance':
            if (n <= 2 and m >= n + 5) or n <= 1:      # armee presque detruite : on se regroupe
                s.stance = 'hold'
        elif n >= self.wave or (n >= self.wave - 3 and m <= n - 2):
            s.stance = 'advance'

    def _pick(self, enemy):
        g = self.g
        share = {k: 0.0 for k in KINDS}
        for u in enemy:
            share[u.kind] += 1.0 / max(1, len(enemy))
        base = {'soldier': 3.0, 'archer': 2.0, 'knight': 1.5, 'heavy': 1.0}
        w = {}
        for k in KINDS:
            adv = sum(share[e] * (BONUS.get((k, e), 1.0) - BONUS.get((e, k), 1.0)) for e in KINDS)
            w[k] = max(0.2, base[k] * (1.0 + adv * 1.5))
        r = g.rng.random() * sum(w.values())
        for k in KINDS:
            r -= w[k]
            if r <= 0:
                return k
        return 'soldier'
