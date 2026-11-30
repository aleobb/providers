"""Contrato con la base (la define aleobb/finanzas): tablas, columnas y buckets de Supabase que usa providers.

Recorre el código con `ast` y comprueba que todo lo que se ve escrito literalmente esté declarado en
integrations/supabase_sync/contrato_supabase.json. Lo armado dinámicamente (por ejemplo `fields` o `patch`)
no se puede ver: esas columnas se declaran a mano en el manifiesto.
"""
import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFIESTO = ROOT / "integrations" / "supabase_sync" / "contrato_supabase.json"
METODOS = {"select", "select_one", "insert", "insert_one", "update", "rpc", "upload"}
PARAMS_RESERVADOS = {"select", "order", "limit", "offset", "or", "and", "not"}
CARPETAS_EXCLUIDAS = {"tests", "venv", "node_modules"}


def _partir(texto):
    """Divide por comas del nivel superior (las de las relaciones embebidas no cuentan)."""
    partes, nivel, actual = [], 0, ""
    for c in texto:
        nivel += (c == "(") - (c == ")")
        if c == "," and nivel == 0:
            partes.append(actual)
            actual = ""
        else:
            actual += c
    return partes + [actual]


def _columnas_select(texto, tabla, usos):
    for parte in (p.strip() for p in _partir(texto)):
        if parte in ("", "*"):
            continue
        embebida = re.fullmatch(r"(?:\w+:)?(\w+)(?:![\w.]+)?\((.*)\)", parte)
        if embebida:
            usos["tablas"].add(embebida.group(1))
            _columnas_select(embebida.group(2), embebida.group(1), usos)
        else:
            usos["columnas"].add((tabla, parte.split(":")[-1].strip()))


def _claves(diccionario, tabla, usos):
    """Columnas de un diccionario literal de filtros, parche o fila; ignora los `**spread` y los parámetros reservados."""
    if not isinstance(diccionario, ast.Dict):
        return
    for clave, valor in zip(diccionario.keys, diccionario.values):
        if not (isinstance(clave, ast.Constant) and isinstance(clave.value, str)):
            continue
        if clave.value == "select" and isinstance(valor, ast.Constant) and isinstance(valor.value, str):
            _columnas_select(valor.value, tabla, usos)
        elif clave.value == "order" and isinstance(valor, ast.Constant) and isinstance(valor.value, str):
            usos["columnas"].update((tabla, o.split(".")[0].strip()) for o in valor.value.split(","))
        elif clave.value not in PARAMS_RESERVADOS:
            usos["columnas"].add((tabla, clave.value))


def usos_de(fuente):
    """Tablas, columnas, funciones y buckets que el código de `fuente` pide al cliente de Supabase."""
    usos = {"tablas": set(), "columnas": set(), "funciones": set(), "buckets": set()}
    arbol = ast.parse(fuente)
    constantes = {
        n.targets[0].id: n.value.value
        for n in arbol.body
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
        and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)
    }
    for n in ast.walk(arbol):
        if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in METODOS and n.args):
            continue
        if not ast.unparse(n.func.value).endswith("client"):
            continue
        primero = n.args[0]
        nombre = primero.value if isinstance(primero, ast.Constant) else constantes.get(getattr(primero, "id", None))
        if not isinstance(nombre, str):
            continue
        metodo = n.func.attr
        if metodo == "rpc":
            usos["funciones"].add(nombre)
        elif metodo == "upload":
            usos["buckets"].add(nombre)
        else:
            usos["tablas"].add(nombre)
            for argumento in n.args[1:3]:
                _claves(argumento, nombre, usos)
    return usos


def usos_del_repo():
    total = {"tablas": set(), "columnas": set(), "funciones": set(), "buckets": set()}
    for ruta in sorted(ROOT.rglob("*.py")):
        partes = set(ruta.relative_to(ROOT).parts[:-1])
        if partes & CARPETAS_EXCLUIDAS or any(p.startswith(".") for p in partes):
            continue
        for clave, valores in usos_de(ruta.read_text(encoding="utf-8")).items():
            total[clave] |= valores
    return total


def manifiesto():
    return json.loads(MANIFIESTO.read_text(encoding="utf-8"))


def test_manifiesto_bien_formado():
    m = manifiesto()
    assert m["version"] == 1
    assert isinstance(m["tablas"], dict) and m["tablas"]
    for tabla, columnas in m["tablas"].items():
        assert isinstance(columnas, list), tabla
        assert all(isinstance(c, str) and c for c in columnas), tabla
        assert len(columnas) == len(set(columnas)), f"columnas repetidas en {tabla}"
    assert all(isinstance(x, str) for x in m["funciones"] + m["buckets"])


def test_el_escaneo_ve_el_codigo():
    """Evita que el contrato pase en vacío si el escaneo deja de encontrar llamadas."""
    usos = usos_del_repo()
    assert len(usos["tablas"]) >= 8
    assert len(usos["columnas"]) >= 30
    assert {"Comprobantes", "ejecucion-logs"} <= usos["buckets"]


def test_las_tablas_usadas_estan_declaradas():
    sin_declarar = usos_del_repo()["tablas"] - set(manifiesto()["tablas"])
    assert not sin_declarar, f"Tablas usadas y no declaradas en contrato_supabase.json: {sorted(sin_declarar)}"


def test_las_columnas_escritas_en_el_codigo_estan_declaradas():
    tablas = manifiesto()["tablas"]
    sin_declarar = sorted(f"{t}.{c}" for t, c in usos_del_repo()["columnas"] if c not in tablas.get(t, []))
    assert not sin_declarar, f"Columnas usadas y no declaradas en contrato_supabase.json: {sin_declarar}"


def test_los_buckets_y_funciones_usados_estan_declarados():
    usos, m = usos_del_repo(), manifiesto()
    assert usos["buckets"] <= set(m["buckets"]), sorted(usos["buckets"] - set(m["buckets"]))
    assert usos["funciones"] <= set(m["funciones"]), sorted(usos["funciones"] - set(m["funciones"]))


def test_no_quedan_declaraciones_sin_uso():
    """Una tabla, un bucket o una función declarados que el código ya no usa se deben retirar del manifiesto."""
    usos, m = usos_del_repo(), manifiesto()
    assert not set(m["tablas"]) - usos["tablas"], sorted(set(m["tablas"]) - usos["tablas"])
    assert not set(m["buckets"]) - usos["buckets"], sorted(set(m["buckets"]) - usos["buckets"])
    assert not set(m["funciones"]) - usos["funciones"], sorted(set(m["funciones"]) - usos["funciones"])


def test_el_escaneo_detecta_un_uso_nuevo_no_declarado():
    fuente = '''
BUCKET = "Otro"
def f(client, self):
    client.select("comprobantes", {"zzz": "eq.1", "select": "id,rel(col_x)", "order": "creada_at.desc,id"})
    self.client.update("tabla_nueva", {"id": "eq.1"}, {"campo": 1, **resto})
    client.rpc("funcion_nueva", {"a": 1})
    client.upload(BUCKET, "x", b"", "text/plain")
    otro.insert("nada", {"x": 1})
'''
    u = usos_de(fuente)
    assert u["tablas"] == {"comprobantes", "rel", "tabla_nueva"}
    assert u["columnas"] == {("comprobantes", "zzz"), ("comprobantes", "id"), ("rel", "col_x"), ("comprobantes", "creada_at"), ("tabla_nueva", "id"), ("tabla_nueva", "campo")}
    assert u["funciones"] == {"funcion_nueva"}
    assert u["buckets"] == {"Otro"}
