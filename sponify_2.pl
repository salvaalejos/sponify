:- encoding(utf8).
:- dynamic cancion/2, genero/2, persona/2, gusta/2, prefiere_genero/2, rechaza_genero/2.
:- discontiguous cancion/2, genero/2, persona/2, gusta/2, prefiere_genero/2, rechaza_genero/2.

% ----------------------------------------------------------------------------
% CATÁLOGO DE CANCIONES: cancion(Id, Titulo)
% ----------------------------------------------------------------------------

cancion(neverita, 'Neverita').
cancion(ojitos_lindos, 'Ojitos Lindos').
cancion(si_veo_a_tu_mama, 'Si Veo a Tu Mamá').
cancion(extasis, 'Éxtasis').
cancion(aca_entre_nos, 'Acá Entre Nos').
cancion(un_millon_de_primaveras, 'Un Millón de Primaveras').
cancion(cien_anos, 'Cien Años').
cancion(lo_legal, 'Lo Legal').
cancion(las_noches, 'Las Noches').
cancion(bipolar, 'Bipolar').
cancion(safaera, 'Safaera').
cancion(baby, 'Baby').
cancion(secreto, 'Secreto').
cancion(la_gente_esta_muy_loca, 'La Gente Está Muy Loca').
cancion(sorry, 'Sorry').
cancion(el_rey, 'El Rey').
cancion(ella_baila_sola, 'Ella Baila Sola').
cancion(titanium, 'Titanium').

% ----------------------------------------------------------------------------
% GÉNEROS POR CANCIÓN
% ----------------------------------------------------------------------------

genero(neverita, urbano).
genero(neverita, pop_latino).
genero(neverita, synth_pop).

genero(ojitos_lindos, urbano).
genero(ojitos_lindos, pop_latino).
genero(ojitos_lindos, indie_pop).

genero(si_veo_a_tu_mama, urbano).
genero(si_veo_a_tu_mama, pop_latino).
genero(si_veo_a_tu_mama, bossa_pop).

genero(extasis, urbano).
genero(extasis, pop_latino).
genero(extasis, romantico).

genero(aca_entre_nos, regional_mexicano).
genero(aca_entre_nos, ranchera).
genero(aca_entre_nos, mariachi).

genero(un_millon_de_primaveras, regional_mexicano).
genero(un_millon_de_primaveras, ranchera).
genero(un_millon_de_primaveras, mariachi).

genero(cien_anos, regional_mexicano).
genero(cien_anos, bolero).
genero(cien_anos, ranchera).

genero(lo_legal, regional_mexicano).
genero(lo_legal, banda).
genero(lo_legal, romantico).

genero(las_noches, regional_mexicano).
genero(las_noches, corridos_tumbados).
genero(las_noches, sad_sierreno).

genero(bipolar, regional_mexicano).
genero(bipolar, corridos_tumbados).
genero(bipolar, urbano).

genero(safaera, perreo).
genero(safaera, dembow).
genero(safaera, urbano).

genero(baby, pop_ingles).
genero(baby, teen_pop).

genero(secreto, trap_latino).
genero(secreto, urbano).

genero(la_gente_esta_muy_loca, electronica).
genero(la_gente_esta_muy_loca, electro_house).

genero(sorry, pop_ingles).
genero(sorry, dance_pop).

genero(el_rey, regional_mexicano).
genero(el_rey, ranchera).
genero(el_rey, mariachi).

genero(ella_baila_sola, regional_mexicano).
genero(ella_baila_sola, corridos_tumbados).

genero(titanium, electronica).
genero(titanium, pop_ingles).
genero(titanium, electro_house).

% ----------------------------------------------------------------------------
% PERFILES DE PERSONAS: persona(Id, Nombre)
% ----------------------------------------------------------------------------

persona(salvador, 'Salvador').
persona(maria, 'María').
persona(mariana, 'Mariana').
persona(david, 'David').
persona(martin, 'Martín').

% Canciones favoritas
gusta(salvador, neverita).
gusta(salvador, aca_entre_nos).
gusta(salvador, las_noches).
gusta(salvador, cien_anos).

gusta(maria, ojitos_lindos).
gusta(maria, baby).

gusta(mariana, aca_entre_nos).
gusta(mariana, lo_legal).

gusta(david, la_gente_esta_muy_loca).
gusta(david, safaera).
% Martín no tiene favoritas del catálogo actual (caso sin coincidencias)

% Géneros preferidos
prefiere_genero(salvador, romantico).
prefiere_genero(salvador, banda).
prefiere_genero(maria, romantico).
prefiere_genero(mariana, bolero).
prefiere_genero(david, pop_ingles).
prefiere_genero(martin, jazz).
prefiere_genero(martin, rock_clasico).

% Géneros rechazados
rechaza_genero(salvador, perreo).
rechaza_genero(salvador, pop_ingles).
rechaza_genero(salvador, trap_latino).
rechaza_genero(salvador, electronica).

rechaza_genero(maria, corridos_tumbados).
rechaza_genero(maria, perreo).

rechaza_genero(mariana, urbano).
rechaza_genero(mariana, electronica).

rechaza_genero(david, regional_mexicano).

rechaza_genero(martin, urbano).
rechaza_genero(martin, regional_mexicano).
rechaza_genero(martin, electronica).
rechaza_genero(martin, pop_ingles).

% ----------------------------------------------------------------------------
% REGLAS DE INFERENCIA Y PUNTUACIÓN
% ----------------------------------------------------------------------------

% Géneros de interés inferidos desde preferencias explícitas y favoritas
genero_de_interes(Persona, Genero) :-
    ( prefiere_genero(Persona, Genero)
    ; gusta(Persona, Cancion), genero(Cancion, Genero)
    ),
    \+ rechaza_genero(Persona, Genero).

generos_de_interes(Persona, Generos) :-
    findall(G, genero_de_interes(Persona, G), Lista),
    sort(Lista, Generos).

% Candidata: existe en el catálogo, no es favorita y no tiene géneros rechazados
cancion_candidata(Persona, Cancion) :-
    cancion(Cancion, _),
    \+ gusta(Persona, Cancion),
    \+ (genero(Cancion, G), rechaza_genero(Persona, G)).

% Cuenta cuántos géneros de interés coinciden con una candidata
puntuacion_cancion(Persona, Cancion, Puntuacion) :-
    cancion_candidata(Persona, Cancion),
    findall(G, (genero(Cancion, G), genero_de_interes(Persona, G)), Coincidencias),
    sort(Coincidencias, Unicas),
    length(Unicas, Puntuacion).

% Candidatas con al menos 1 coincidencia
candidatas_con_puntuacion(Persona, Lista) :-
    findall(P-C, (puntuacion_cancion(Persona, C, P), P > 0), Lista).

% Canciones empatadas con la puntuación máxima
mejores_recomendaciones(Persona, Max, Mejores) :-
    candidatas_con_puntuacion(Persona, Lista),
    max_member(Max-_, Lista),
    findall(C, member(Max-C, Lista), Mejores).

% Consulta lógica pura: devuelve los títulos recomendados (o [] si no hay)
recomendar(Persona, Titulos) :-
    ( mejores_recomendaciones(Persona, _, Mejores) ->
        findall(T, (member(C, Mejores), cancion(C, T)), Titulos)
    ; Titulos = []
    ).

% ----------------------------------------------------------------------------
% PRESENTACIÓN DE RESULTADOS
% ----------------------------------------------------------------------------

recomendar(Persona) :-
    \+ persona(Persona, _),
    write('El perfil no existe: '), writeln(Persona),
    !.
recomendar(Persona) :-
    persona(Persona, Nombre),
    generos_de_interes(Persona, Generos),
    write('Perfil: '), writeln(Nombre),
    write('Géneros de interés: '), writeln(Generos),
    ( mejores_recomendaciones(Persona, Max, Mejores) ->
        write('Coincidencias: '), writeln(Max),
        writeln('Recomendaciones:'),
        forall(member(C, Mejores), (
            cancion(C, Titulo),
            write('- '), writeln(Titulo)
        ))
    ; writeln('No se encontraron recomendaciones.')
    ).

probar_todos :-
    forall(persona(P, _), (recomendar(P), nl)).

% ----------------------------------------------------------------------------
% EJEMPLOS DE CONSULTAS:
%   ?- recomendar(salvador).
%   ?- recomendar(maria).
%   ?- recomendar(mariana).
%   ?- recomendar(david).
%   ?- recomendar(martin).
%   ?- recomendar(salvador, Titulos).
%   ?- generos_de_interes(salvador, Generos).
%   ?- candidatas_con_puntuacion(salvador, Lista).
%   ?- probar_todos.
% ----------------------------------------------------------------------------

% ----------------------------------------------------------------------------
% DATOS AGREGADOS DESDE SPONIFY (se añaden automáticamente debajo)
% ----------------------------------------------------------------------------

cancion(la_incondicional, 'La incondicional').
genero(la_incondicional, balada).
