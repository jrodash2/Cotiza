from base64 import b64encode

from django import template

register = template.Library()


@register.filter
def q(valor):
    return f'Q {valor:,.2f}'


_UNIDADES = ('cero un dos tres cuatro cinco seis siete ocho nueve diez once doce trece '
             'catorce quince dieciséis diecisiete dieciocho diecinueve veinte veintiún '
             'veintidós veintitrés veinticuatro veinticinco veintiséis veintisiete '
             'veintiocho veintinueve').split()
_DECENAS = ['', '', '', 'treinta', 'cuarenta', 'cincuenta', 'sesenta', 'setenta', 'ochenta', 'noventa']
_CENTENAS = ['', 'ciento', 'doscientos', 'trescientos', 'cuatrocientos', 'quinientos',
             'seiscientos', 'setecientos', 'ochocientos', 'novecientos']


def cardinal(n):
    if n < 30:
        return _UNIDADES[n]
    if n < 100:
        decena, resto = divmod(n, 10)
        return _DECENAS[decena] + (' y ' + cardinal(resto) if resto else '')
    if n == 100:
        return 'cien'
    for base, singular, plural in ((10**18, 'un trillón', 'trillones'),
                                   (10**12, 'un billón', 'billones'),
                                   (10**6, 'un millón', 'millones'), (1000, 'mil', 'mil')):
        if n >= base:
            parte, resto = divmod(n, base)
            prefijo = singular if parte == 1 else cardinal(parte) + ' ' + plural
            break
    else:
        centenas, resto = divmod(n, 100)
        prefijo = _CENTENAS[centenas]
    return prefijo + (' ' + cardinal(resto) if resto else '')


@register.filter
def letras(valor):
    entero, centavos = divmod(int(valor * 100), 100)
    texto = cardinal(entero)
    if entero and entero % 1000000 == 0:
        texto += ' de'
    texto += ' quetzal' if entero == 1 else ' quetzales'
    if centavos:
        texto += ' con ' + cardinal(centavos) + (' centavo' if centavos == 1 else ' centavos')
    else:
        texto += ' exacto' if entero == 1 else ' exactos'
    return texto.capitalize()


@register.filter
def png(datos):
    return 'data:image/png;base64,' + b64encode(datos).decode('ascii')
