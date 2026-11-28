"""Spanish titles, descriptions and uses of every source, for the Almanac (merged by build/catalog.py as i18n.es).

Not a source module (no Source subclass), so the registry ignores it. Keys are source ids.
"""

ES = {
    "boundaries": {
        "title": "Marco Geoestadístico Nacional: departamentos y municipios",
        "description": "Contornos de los 33 departamentos (incluida Bogotá D.C.) y de los 1.122 municipios y áreas no "
        "municipalizadas, con sus códigos DIVIPOLA (2 dígitos el departamento, 5 el municipio). La geometría se "
        "simplifica a ~450 m para el mapa de hexágonos.",
        "used_for": ["Tierra y agua", "Fronteras departamentales", "Municipio de cada hexágono"],
    },
    "natural_earth": {
        "title": "Natural Earth 1:10m (países, lagos, ríos)",
        "description": "Países vecinos (Venezuela, Brasil, Perú, Ecuador, Panamá; dibujados con niebla), lagos y ríos principales.",
        "used_for": ["Tierra extranjera", "Lagos", "Ríos"],
    },
    "natural_earth_roads": {
        "title": "Natural Earth 1:10m: vías y ferrocarriles",
        "description": "Vías principales y ferrocarriles como trazado a escala 1:10m. Se dibujan como arte del mapa, no como "
        "estadística: el trazado está generalizado y no tiene datos de tráfico.",
        "used_for": ["Vías principales en el mapa", "Ferrocarriles en el mapa"],
    },
    "etopo": {
        "title": "ETOPO1: modelo global de relieve",
        "description": "Elevación del terreno y profundidad del mar, muestreadas cada ~3,7 km. El relieve de cada hexágono "
        "(plano, colinas, montañas, cumbres) sale de la media y la dispersión de sus muestras.",
        "used_for": ["Relieve (colinas, montañas)", "Sombreado", "Profundidad del mar"],
    },
    "landcover": {
        "title": "ESA WorldCover 2021 (cobertura del suelo a 10 m)",
        "description": "Cobertura global a 10 m a partir de Sentinel-1 y -2, servida por Terrascope a 0,01° (~1,1 km) por "
        "píxel y leída de nuevo en sus 11 clases por los colores fijos de su leyenda.",
        "used_for": ["Bioma de cada hexágono", "Proporciones de bosque, cultivos, pastizal y construido"],
    },
    "dane_population": {
        "title": "Proyecciones de población municipal por área, 2018–2042 (post-Censo 2018)",
        "description": "Estimaciones y proyecciones oficiales del DANE para cada municipio, separadas en cabecera municipal "
        "y centros poblados y rural disperso, a partir del Censo Nacional de Población y Vivienda 2018.",
        "used_for": ["Población de ciudades y departamentos", "Crecimiento desde 2018", "Lentes de densidad y urbanización"],
    },
    "dane_value_added": {
        "title": "Valor agregado municipal, 2011–2024p (base 2015)",
        "description": "Valor agregado bruto de cada municipio en pesos corrientes (indicador de importancia económica "
        "municipal del DANE), en actividades primarias, secundarias y terciarias. El último año es provisional.",
        "used_for": ["Oro (valor agregado)", "Rendimientos de Alimento, Producción y Comercio", "Lente de producción por persona"],
    },
    "dane_gdp_dept": {
        "title": "PIB departamental por actividad económica, 2005–2025pr",
        "description": "Valor agregado de cada departamento por las 12 grandes ramas de actividad, pesos corrientes.",
        "used_for": ["Referencia del PIB departamental"],
    },
    "divipola": {
        "title": "DIVIPOLA: códigos y coordenadas de las cabeceras municipales",
        "description": "El registro oficial de municipios: código DIVIPOLA, nombre, departamento, tipo y la longitud y latitud de la cabecera.",
        "used_for": ["Posición de las ciudades (la cabecera)", "Nombres de municipios"],
    },
    "dane_poverty": {
        "title": "Pobreza multidimensional (IPM) y necesidades básicas insatisfechas (NBI) por municipio, Censo 2018",
        "description": "Proporción de personas en pobreza multidimensional (IPM: 15 privaciones en educación, niñez, "
        "trabajo, salud y vivienda) y con necesidades básicas insatisfechas (NBI), del censo de 2018. Son las únicas "
        "cifras municipales de pobreza que publica el DANE.",
        "used_for": ["Lentes de pobreza (IPM, NBI)", "Paneles de ciudades y departamentos"],
    },
    "snies": {
        "title": "Matrícula en educación superior por municipio (2021)",
        "description": "Estudiantes matriculados en programas técnicos, tecnológicos, universitarios, de especialización, "
        "maestría y doctorado, por el municipio donde se ofrece el programa (último año publicado).",
        "used_for": ["Rendimiento de Ciencia", "Lente de estudiantes por cada 1.000 habitantes"],
    },
    "internet": {
        "title": "Accesos fijos a internet por municipio (último trimestre)",
        "description": "Suscripciones a internet fijo por municipio reportadas por los proveedores a MinTIC, y penetración "
        "por cada 100 habitantes.",
        "used_for": ["Lente de internet"],
    },
    "saber11": {
        "title": "Resultados Saber 11 por municipio (2020, segundo semestre)",
        "description": "Puntaje global promedio (0–500) del examen de Estado de la educación media, por el municipio del colegio.",
        "used_for": ["Lente Saber 11"],
    },
    "health_regime": {
        "title": "Afiliados a salud por municipio y régimen (abril de 2022)",
        "description": "Personas afiliadas al régimen contributivo (aportes de trabajo formal o pensión) frente al "
        "subsidiado (pagado por el Estado). La proporción contributiva es una aproximación habitual al empleo formal.",
        "used_for": ["Lente de trabajo formal"],
    },
    "ports": {
        "title": "Tráfico portuario marítimo y fluvial por zona portuaria (2025)",
        "description": "Toneladas movilizadas por cada sociedad portuaria, sumadas por zona: exportación, importación, "
        "cabotaje, fluvial, transbordo y tránsito.",
        "used_for": ["Puertos en el mapa", "Consejero de Comercio"],
    },
    "airports": {
        "title": "Pasajeros por aeropuerto (2025) y ubicación",
        "description": "Pasajeros que embarcan en vuelos comerciales en cada aeropuerto colombiano (tráfico origen–destino "
        "de la Aerocivil), ubicados con las coordenadas de OurAirports.",
        "used_for": ["Aeropuertos en el mapa", "Consejero de Comercio"],
    },
    "power_plants": {
        "title": "Centrales eléctricas: Global Power Plant Database y proyectos renovables de la UPME",
        "description": "Las grandes centrales hidráulicas, a gas y a carbón del sistema (WRI GPPD v1.3, más Hidroituango) "
        "y los proyectos solares y eólicos registrados en la UPME (en la cabecera de su municipio).",
        "used_for": ["Centrales en el mapa", "Consejero de Energía"],
    },
    "oil_fields": {
        "title": "Producción fiscalizada de crudo por campo (2025)",
        "description": "Barriles de crudo producidos en 2025 en cada campo, con sus coordenadas y operador.",
        "used_for": ["Campos petroleros en el mapa", "Consejero de Energía"],
    },
    "mining": {
        "title": "Producción minera que pagó regalías, por municipio (2025)",
        "description": "Volúmenes de oro, plata, platino, carbón, níquel y esmeraldas por los que se pagaron regalías. "
        "La minería informal e ilegal (buena parte del oro) no está en estas cifras.",
        "used_for": ["Minas en el mapa", "Consejero de Energía y recursos"],
    },
    "runap": {
        "title": "RUNAP: registro único nacional de áreas protegidas",
        "description": "Límites, categoría y área de cada área protegida registrada. El mapa usa las del sistema nacional "
        "(Parques Nacionales Naturales, santuarios, Vía Parque…).",
        "used_for": ["Parques nacionales (maravillas)", "Tierra protegida en el mapa"],
    },
    "dane_ages": {
        "title": "Proyecciones de población por municipio, área, sexo y edad, 2018–2042",
        "description": "Población proyectada por el DANE para cada municipio por sexo y año de edad (base CNPV 2018). "
        "La fila Generaciones de la vista de ciudad usa 2025, todas las áreas, ambos sexos.",
        "used_for": ["Vista de ciudad: Generaciones (residentes por edad)", "Edad mediana de las ciudades"],
    },
}
