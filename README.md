# Tabulatuurit

## Sovelluksen toiminnot
* Sovelluksessa käyttäjät pystyvät jakamaan tabulatuureja ja sointuja kappaleiden kitaraosioista.
* Käyttäjä pystyy luomaan tunnuksen ja kirjautumaan sisään sovellukseen.
* Käyttäjä pystyy lisäämään sovellukseen tabulatuureja ja muokkaamaan ja poistamaan niitä.
* Käyttäjä näkee sovellukseen lisätyt tabulatuurit.
* Käyttäjä pystyy etsimään tabulatuureja hakusanalla tai muulla perusteella. 
* Sovelluksessa on käyttäjäsivut, jotka näyttävät jokaisesta käyttäjästä tilastoja, kuten arvostelut tabulatuurien tarkkuudesta, käyttäjän lisäämien tabulatuurien määrän ja käyttäjän antamat arvostelut
* Käyttäjä voi valita seuraavia luokitteluja: 
  * Genre: Rock, Metal, Jazz tai Pop.
  * Vaikeustaso: Kokenut, keskiverto tai aloittelija.
* Käyttäjät pystyvät kommentoimaan ja antamaan arvosanan tabulatuureista.

## Sovelluksen asennus

Luo ensin virtuaaliympäristö ja käynnistä se:
```
$ python3 -m venv venv
$ source venv/bin/activate
```
Asenna `flask`-kirjasto:
```
$ pip install flask
```
Luo tietokannan taulut ja lisää alkutiedot:
```
$ sqlite3 database.db < schema.sql
$ sqlite3 database.db < init.sql
```
Käynnistä sovellus:
```
$ flask run
```
Sovellus avautuu osoitteessa: http://127.0.0.1:5000.
