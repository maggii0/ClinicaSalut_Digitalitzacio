from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from .models import Pacient, Metge, Cita, EstatCita, PreferenciaContacte


async def seed_if_empty(db: AsyncSession) -> None:
    result = await db.execute(select(Metge).limit(1))
    if result.scalar_one_or_none() is not None:
        return

    metges = [
        Metge(nom="Marta", cognom="Puig Ferrer", especialitat="Medicina General", email="m.puig@clinicasalut.local"),
        Metge(nom="Jordi", cognom="Roca Mas", especialitat="Cardiologia", email="j.roca@clinicasalut.local"),
        Metge(nom="Anna", cognom="Vila Soler", especialitat="Traumatologia", email="a.vila@clinicasalut.local"),
    ]
    db.add_all(metges)
    await db.flush()

    # RGPD: sample PII data — never log to stdout
    pacients = [
        Pacient(nom="Pau", cognom="Casals Vendrell", data_naixement="1985-03-12", email="pau.casals@example.cat", telefon="600111222", language_preference="ca"),
        Pacient(nom="Montserrat", cognom="Bosch Pla", data_naixement="1972-07-28", email="m.bosch@example.cat", telefon="600333444", language_preference="ca"),
        Pacient(nom="Arnau", cognom="Mas Torrent", data_naixement="1990-11-05", email="arnau.mas@example.cat", telefon="600555666", language_preference="ca"),
        Pacient(nom="Laia", cognom="Vidal Camps", data_naixement="2001-02-14", email="laia.vidal@example.cat", telefon="600777888", language_preference="es"),
        Pacient(nom="Bernat", cognom="Pons Esteve", data_naixement="1965-09-30", email="bernat.pons@example.cat", telefon="600999000", language_preference="ca"),
    ]
    db.add_all(pacients)
    await db.flush()

    now = datetime.now(timezone.utc)
    demo_summary = '{"motiu_principal": "Dolor al pit i dificultat per respirar", "durada": "3 dies", "severitat": "7/10", "simptomes_associats": ["fatiga", "tos seca"], "notes_adicionals": "Empitjora de nit", "resum_per_metge": "Pacient masculí de 58 anys presenta dolor toràcic d\'inici fa 3 dies, severitat 7/10, associat a fatiga i tos seca que empitjora nocturnament. Cal descartar patologia cardíaca i respiratòria urgent."}'

    cites = [
        Cita(pacient_id=pacients[0].id, metge_id=metges[0].id, data_hora=now + timedelta(hours=25), estat=EstatCita.confirmada, motiu="Revisió anual", preferencia_contacte=PreferenciaContacte.email),
        Cita(pacient_id=pacients[1].id, metge_id=metges[1].id, data_hora=now + timedelta(days=3), estat=EstatCita.pendent, motiu="Dolor al pit", preferencia_contacte=PreferenciaContacte.email, chatbot_summary=demo_summary),
        Cita(pacient_id=pacients[2].id, metge_id=metges[2].id, data_hora=now - timedelta(days=2), estat=EstatCita.completada, motiu="Lesió genoll"),
        Cita(pacient_id=pacients[3].id, metge_id=metges[0].id, data_hora=now + timedelta(days=7), estat=EstatCita.pendent, motiu="Grip persistent"),
    ]
    db.add_all(cites)
    await db.commit()
