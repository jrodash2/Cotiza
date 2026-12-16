def seccion(titulo, *filas):
    return {'titulo': titulo, 'actos': [
        {'nombre': nombre, 'detalle': detalle, 'nota': ''} for nombre, detalle in filas
    ]}


def programa(ejemplo=False):
    bloques = [
        seccion('Llamamiento a la adoración',
                ('Lectura bíblica', 'Salmo 95:1-3'),
                ('Himno # 90', 'Venid fieles todos'),
                ('Oración de invocación', 'Hna. Nasly Vargas'),
                ('Bienvenida', ''),
                ('Himno # 97', 'Oíd un son en alta esfera'),
                ('Participación de Adviento y jóvenes', ''),
                ('Coros', 'Mi corazón contento está · Viva la fe, viva la esperanza, viva el amor · Testifiquemos · Solamente en Cristo')),
        seccion('Confesión y súplica de perdón',
                ('Oración', 'Hna. Loida Mendoza'),
                ('Lectura', 'Números 14:17-19'),
                ('Himno # 52 (anexo)', 'Al mundo paz nació Jesús')),
        seccion('Proclamación de la palabra',
                ('Oración de iluminación', 'Hna. Gilma Marroquín'),
                ('Lectura bíblica A.T.', 'Isaías 40:1-11 · Hna. Monserrat de León'),
                ('Lectura bíblica N.T.', '2 Pedro 3:8-15 · Hno. Oscar Cruz'),
                ('Coros', 'En el nombre de Jesús · Él me levantará · No daré mi vida a nadie más'),
                ('Lectura del Evangelio', 'Marcos 1:1-8 · Hno. Rolando Ruiz'),
                ('Mensaje', 'Hno. Rolando Ruiz')),
        seccion('Respuesta a la palabra',
                ('Diezmos y ofrendas', ''), ('Coros', 'Traemos la ofrenda a la casa'),
                ('Oración', 'Hna. Sheny de Cruz')),
        seccion('Envío a la misión',
                ('Anuncios y privilegios', 'Hno. Constantino Sánchez'),
                ('Himno # 35', 'Dios te bendiga'),
                ('Oración final', 'Hna. Gilda Reyes')),
    ]
    if ejemplo:
        bloques[2]['actos'][-1]['nota'] = 'Tema: Una voz en el desierto que consuela, prepara y sostiene.'
    else:
        for bloque in bloques:
            for acto in bloque['actos']:
                if acto['nombre'].startswith('Himno #'):
                    acto['nombre'] = 'Himno #'
                acto['detalle'] = ''
    return bloques
