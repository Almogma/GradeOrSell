"""The persons on Pokémon's trainer cards, by hand from the card lists of 2026-12.

Only a person with a name counts. "Judge" or "Lass" is a role that anybody can have, and "Potion" is
a thing: such cards show nobody.
"""

PEOPLE = tuple(
    """
AZ|Aaron|Aarune|Acerola|Adaman|Agatha|Allister|Amarys|Anthea|Archie|Arezu|Arven|Ash|Atticus|Avery|
Barry|Bea|Bebe|Bede|Bellelba|Bertha|Bianca|Bill|Billy|Blaine|Blanche|Blue|Bonnie|Brandon|Brassius|
Brawly|Briar|Brigette|Brock|Bruno|Brycen|Brycen-Man|Buck|Caitlin|Canari|Candela|Candice|Cara Liss|
Carmine|Cas|Cassiopeia|Cassius|Cedric Juniper|Celio|Charity|Charon|Cheren|Cheryl|Chili|Choy|Cilan|
Clavell|Clay|Clemont|Clive|Colress|Concordia|Corbeau|Crasher Wake|Cress|Crispin|Cyllene|Cynthia|
Cyrano|Cyrus|Daisy|Dan|Dana|Dawn|Dendra|Diantha|Drasna|Drayton|Elesa|Emma|Emmet|Eri|Erika|Ethan|
Evelyn|Faba|Falkner|Fantina|Felicity|Fennel|Flannery|Flint|Gardenia|Geeta|Ghetsis|Giacomo|Giovanni|
Gladion|Gloria|Gordie|Grant|Green|Grimsley|Grisham|Grusha|Guzma|Gwynn|Hala|Hapu|Hassel|Hau|Hilda|Honey|
Hop|Hugh|Ilima|Imakuni?|Ingo|Iono|Irida|Iris|Iscan|Jacinthe|Jackie|Jacq|James|Janine|Jasmine|Jessie|
Jett|Jim|Kabu|Kahili|Kamado|Karen|Katy|Kiawe|Kieran|Klara|Kofu|Koga|Korrina|Lacey|Lana|Lance|Lanette|
Larry|Lawrence III|Lebanne|Leon|Lida|Lillie|Lisia|Liza|Looker|Lorelei|Lt. Surge|Lt. Yoshida|Lucian|
Lusamine|Lysandre|Mallow|Marley|Marnie|Mars|Mary|Maxie|Mela|Melony|Milo|Mina|Miriam|Misty|Molayne|
Morgan|Morty|Mr. Briney|Mr. Fuji|Mr. Stone|Mustard|N|Nanu|Naveen|Nemona|Nessa|Nita|Norman|O'Nare|
Oleana|Olivia|Olympia|Opal|Ortega|Palmer|Penny|Peonia|Peony|Perrin|Philippe|Phoebe|Piers|Plumeria|
Poppy|Professor Birch|Professor Burnet|Professor Cozmo|Professor Elm|Professor Juniper|
Professor Kukui|Professor Laventon|Professor Magnolia|Professor Oak|Professor Rowan|Professor Sada|
Professor Sycamore|Professor Turo|Professor Willow|Raifort|Raihan|Red|Rika|Riley|Roark|Rosa|Rose|
Roseanne|Roxanne|Roxie|Ryme|Sabrina|Saguaro|Salvatore|Samson Oak|Scott|Serena|Shauna|Shauntal|
Shielbert|Sidney|Siebold|Skyla|Sonia|Sophocles|Sordward|Spark|Steven|Suzukisan|Tarragon|Tate|Thorton|
Tierno|Tory|Trevor|Tulip|Tyme|Urbain|Volkner|Volo|Wallace|Wally|Whitney|Wicke|Will|Winona|Xerosic|
Zinnia|Zisu
""".replace("\n", "").split("|")
)

OTHER_NAMES = {
    "Prof. Oak": "Professor Oak",
    "Imposter Oak": "Professor Oak",
    "Imposter Professor Oak": "Professor Oak",
    "Impostor Professor Oak": "Professor Oak",
    "Professor Roawn": "Professor Rowan",
    "Professor Sarada": "Professor Sada",
}
"""A second spelling, a mistake of the source, or somebody who is dressed as him."""
