import enum
import uuid
from datetime import date, datetime
from sqlalchemy import (
    Date, DateTime, Enum, ForeignKey, Index, Integer, UniqueConstraint, SmallInteger, String, Text, Boolean, Float, func, text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .db import Base


def pk():
    return mapped_column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))


def now():
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class KitStatus(str, enum.Enum):
    fabricado = "fabricado"
    inventario = "inventario"
    vendido = "vendido"
    reclamado = "reclamado"


class TagStatus(str, enum.Enum):
    en_kit = "en_kit"
    disponible = "disponible"
    vinculada = "vinculada"
    reemplazada = "reemplazada"
    baja = "baja"


class AssetStatus(str, enum.Enum):
    registrado = "registrado"
    leido = "leido"
    por_confirmar = "por_confirmar"
    necesita_foto = "necesita_foto"
    faltan_datos = "faltan_datos"
    completo = "completo"


class ReadingStatus(str, enum.Enum):
    procesando = "procesando"
    lista = "lista"
    necesita_foto = "necesita_foto"
    faltan_datos = "faltan_datos"
    error = "error"


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = pk()
    clerk_id: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    email: Mapped[str | None] = mapped_column(String(320))
    name: Mapped[str | None] = mapped_column(String(200))
    first_name: Mapped[str | None] = mapped_column(String(120))
    last_name: Mapped[str | None] = mapped_column(String(160))
    phone_e164: Mapped[str | None] = mapped_column(String(20))  # para agendar; solo se comparte con permiso
    gender: Mapped[str | None] = mapped_column(String(20))  # mujer | hombre | no_binario | prefiero_no_decir
    birth_date: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = now()


class Organization(Base):
    __tablename__ = "organizations"
    id: Mapped[uuid.UUID] = pk()
    name: Mapped[str] = mapped_column(String(200))
    stripe_customer_id: Mapped[str | None] = mapped_column(String(64), unique=True)  # el cliente de Stripe de este hogar
    created_at: Mapped[datetime] = now()


class Membership(Base):
    __tablename__ = "memberships"
    id: Mapped[uuid.UUID] = pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(32), default="owner")
    created_at: Mapped[datetime] = now()
    __table_args__ = (Index("uq_membership", "user_id", "organization_id", unique=True),)


class Property(Base):
    __tablename__ = "properties"
    id: Mapped[uuid.UUID] = pk()
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    address: Mapped[str | None] = mapped_column(String(500))
    street: Mapped[str | None] = mapped_column(String(200))  # calle y numero
    colony: Mapped[str | None] = mapped_column(String(120))
    postal_code: Mapped[str | None] = mapped_column(String(10))
    city: Mapped[str | None] = mapped_column(String(120))
    state: Mapped[str | None] = mapped_column(String(120))
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    search_radius_km: Mapped[int] = mapped_column(Integer, default=15, server_default=text("15"))
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    geocoded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = now()


class Space(Base):
    __tablename__ = "spaces"
    id: Mapped[uuid.UUID] = pk()
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    property_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("properties.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    icon: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[datetime] = now()


class TagBatch(Base):
    __tablename__ = "tag_batches"
    id: Mapped[uuid.UUID] = pk()
    name: Mapped[str] = mapped_column(String(120))
    tags_per_kit: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = now()


class Kit(Base):
    __tablename__ = "kits"
    id: Mapped[uuid.UUID] = pk()
    batch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tag_batches.id"), index=True)
    organization_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("organizations.id"), index=True)
    code_hash: Mapped[str] = mapped_column(String(64), unique=True)
    short_hash: Mapped[str] = mapped_column(String(64), unique=True)
    status: Mapped[KitStatus] = mapped_column(Enum(KitStatus, name="kit_status"), default=KitStatus.fabricado)
    claimed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = now()
    tags: Mapped[list["SmartTag"]] = relationship(back_populates="kit")


class SmartTag(Base):
    __tablename__ = "smart_tags"
    id: Mapped[uuid.UUID] = pk()
    kit_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("kits.id"), index=True)
    organization_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("organizations.id"), index=True)
    token: Mapped[str] = mapped_column(String(64), unique=True)
    status: Mapped[TagStatus] = mapped_column(Enum(TagStatus, name="tag_status"), default=TagStatus.en_kit)
    created_at: Mapped[datetime] = now()
    kit: Mapped[Kit] = relationship(back_populates="tags")


class EquipmentAsset(Base):
    __tablename__ = "equipment_assets"
    id: Mapped[uuid.UUID] = pk()
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    tag_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("smart_tags.id"), unique=True)
    space_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("spaces.id"))
    name: Mapped[str] = mapped_column(String(200))
    status: Mapped[AssetStatus] = mapped_column(Enum(AssetStatus, name="asset_status"), default=AssetStatus.registrado)
    category: Mapped[str | None] = mapped_column(String(80))
    brand: Mapped[str | None] = mapped_column(String(120))
    model: Mapped[str | None] = mapped_column(String(120))
    serial: Mapped[str | None] = mapped_column(String(120))
    extra: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = now()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class AssetReading(Base):
    __tablename__ = "asset_readings"
    id: Mapped[uuid.UUID] = pk()
    asset_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("equipment_assets.id", ondelete="CASCADE"), index=True)
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    source: Mapped[str] = mapped_column(String(20))  # ia | manual
    status: Mapped[ReadingStatus] = mapped_column(Enum(ReadingStatus, name="reading_status"), default=ReadingStatus.procesando)
    fields: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    confidence: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    transcript: Mapped[str | None] = mapped_column(Text)
    model_used: Mapped[str | None] = mapped_column(String(80))
    error: Mapped[str | None] = mapped_column(Text)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = now()


class AssetImage(Base):
    __tablename__ = "asset_images"
    id: Mapped[uuid.UUID] = pk()
    asset_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("equipment_assets.id", ondelete="CASCADE"), index=True)
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # placa | equipo
    storage_key: Mapped[str] = mapped_column(String(500), unique=True)
    content_type: Mapped[str] = mapped_column(String(80))
    uploaded: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = now()


class AssetEvent(Base):
    """Historial de solo agregar."""
    __tablename__ = "asset_events"
    id: Mapped[uuid.UUID] = pk()
    asset_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("equipment_assets.id", ondelete="CASCADE"), index=True)
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    type: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = now()


class ClaimAttempt(Base):
    __tablename__ = "claim_attempts"
    id: Mapped[uuid.UUID] = pk()
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    ip: Mapped[str | None] = mapped_column(String(64), index=True)
    success: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = now()


class AssetDocument(Base):
    """Garantia o factura del equipo (archivo privado en R2). El hash evita procesar dos veces el mismo archivo."""
    __tablename__ = "asset_documents"
    id: Mapped[uuid.UUID] = pk()
    asset_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("equipment_assets.id", ondelete="CASCADE"), index=True)
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # garantia | factura
    filename: Mapped[str] = mapped_column(String(200))
    storage_key: Mapped[str] = mapped_column(String(500), unique=True)
    content_type: Mapped[str] = mapped_column(String(80))
    size: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str | None] = mapped_column(String(64), index=True)
    uploaded: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = now()


class Warranty(Base):
    """Garantia confirmada por la persona: fecha de vencimiento (obligatoria), proveedor y precio (opcionales)."""
    __tablename__ = "warranties"
    id: Mapped[uuid.UUID] = pk()
    asset_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("equipment_assets.id", ondelete="CASCADE"), unique=True)
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("asset_documents.id", ondelete="CASCADE"))
    ends_on: Mapped[date] = mapped_column(Date)
    provider: Mapped[str | None] = mapped_column(String(200))
    price: Mapped[float | None] = mapped_column(Float)  # MXN; se puede corregir despues
    updated_at: Mapped[datetime] = now()


class ModelKnowledge(Base):
    """Base de conocimiento por modelo (marca + modelo normalizados): se busca una vez y se reutiliza.
    Es compartida entre hogares: nunca guarda datos de personas (serie, fotos, direccion)."""
    __tablename__ = "model_knowledge"
    id: Mapped[uuid.UUID] = pk()
    model_key: Mapped[str] = mapped_column(String(200), unique=True)
    brand: Mapped[str] = mapped_column(String(120))
    model: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(20))  # buscando | listo | no_encontrado
    title: Mapped[str | None] = mapped_column(String(300))
    source_url: Mapped[str | None] = mapped_column(String(800))  # primer enlace sugerido
    links: Mapped[list | None] = mapped_column(JSONB, nullable=True)  # hasta 3 paginas: [{url, title}]
    storage_key: Mapped[str | None] = mapped_column(String(500))  # no se usa: no guardamos copias de manuales
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_try_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = now()


class ModelResearchRun(Base):
    """Cada corrida de busqueda de manual (estado, fecha y detalle), para saber que paso."""
    __tablename__ = "model_research_runs"
    id: Mapped[uuid.UUID] = pk()
    model_key: Mapped[str] = mapped_column(String(200), index=True)
    status: Mapped[str] = mapped_column(String(20))  # listo | no_encontrado | error
    detail: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = now()


class CareTask(Base):
    """Cuidado recurrente de un equipo (p. ej. limpiar el filtro cada 3 meses).
    origen: 'sugerencia' (la propone Porfa, por confirmar) o 'manual' (viene del manual del fabricante; fase posterior).
    estado: 'sugerida' (por confirmar), 'confirmada' (la persona dijo 'Me sirve') o 'descartada' ('No aplica')."""
    __tablename__ = "care_tasks"
    id: Mapped[uuid.UUID] = pk()
    asset_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("equipment_assets.id", ondelete="CASCADE"), index=True)
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    detail: Mapped[str | None] = mapped_column(String(300))
    instructions: Mapped[str | None] = mapped_column(Text)
    every_n: Mapped[int] = mapped_column(Integer)
    every_unit: Mapped[str] = mapped_column(String(10))  # dia | semana | mes | anio
    priority: Mapped[str] = mapped_column(String(10), default="media")  # alta | media | baja
    needs_technician: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    source: Mapped[str] = mapped_column(String(12), default="sugerencia")
    status: Mapped[str] = mapped_column(String(12), default="sugerida")
    next_due: Mapped[date] = mapped_column(Date, index=True)
    last_done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = now()


class CareRecord(Base):
    """Cada vez que la persona marca un cuidado como realizado. Solo se agrega."""
    __tablename__ = "care_records"
    id: Mapped[uuid.UUID] = pk()
    task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("care_tasks.id", ondelete="CASCADE"), index=True)
    asset_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("equipment_assets.id", ondelete="CASCADE"), index=True)
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    done_on: Mapped[date] = mapped_column(Date)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = now()


class CareTemplate(Base):
    """Plan de cuidados aprendido una sola vez y compartido: por marca y modelo ('modelo|lg|wa17') o,
    si no hay modelo, por tipo de equipo ('tipo|lavadora'). No guarda datos de ninguna persona.
    source: 'sugerencia' (propuesto por IA, sin verificar) o 'manual' (leido del manual; fase posterior)."""
    __tablename__ = "care_templates"
    id: Mapped[uuid.UUID] = pk()
    key: Mapped[str] = mapped_column(String(300), unique=True)
    kind: Mapped[str] = mapped_column(String(10))  # modelo | tipo
    brand: Mapped[str | None] = mapped_column(String(120))
    model: Mapped[str | None] = mapped_column(String(120))
    category: Mapped[str | None] = mapped_column(String(80))
    items: Mapped[list] = mapped_column(JSONB)
    source: Mapped[str] = mapped_column(String(12), default="sugerencia")
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    planner: Mapped[str | None] = mapped_column(String(80))
    uses: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = now()


class ServiceProvider(Base):
    """Tecnico del directorio compartido (se busca una vez y se reutiliza). No pertenece a ningun hogar.
    Teléfono, dirección y sitio son solo de uso interno: nunca se entregan a las personas usuarias."""
    __tablename__ = "service_providers"
    id: Mapped[uuid.UUID] = pk()
    source: Mapped[str] = mapped_column(String(20))  # maps | manual | fake
    source_id: Mapped[str] = mapped_column(String(200), unique=True)
    name: Mapped[str] = mapped_column(String(300))
    phone_e164: Mapped[str | None] = mapped_column(String(20), index=True)
    website: Mapped[str | None] = mapped_column(String(500))
    address: Mapped[str | None] = mapped_column(String(500))
    city: Mapped[str | None] = mapped_column(String(120), index=True)
    colony: Mapped[str | None] = mapped_column(String(120))
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    specialties: Mapped[list] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    brands: Mapped[list] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    rating: Mapped[float | None] = mapped_column(Float)
    reviews: Mapped[int | None] = mapped_column(Integer)
    hours: Mapped[dict | None] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(20), default="activo")  # activo | descartado
    do_not_call: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    whatsapp_e164: Mapped[str | None] = mapped_column(String(20), index=True)  # solo si su propio sitio dice que atiende por WhatsApp
    whatsapp_source_url: Mapped[str | None] = mapped_column(String(500))  # la pagina donde lo encontramos (evidencia)
    whatsapp_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    answered: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    quotes_given: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    last_called_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # cuando aprobo su verificacion de identidad
    verified_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # el sello vence: hay que repetirla
    verified_first_name: Mapped[str | None] = mapped_column(String(60))  # solo el nombre de pila; nunca el documento ni la foto
    scraped_at: Mapped[datetime] = now()


class TrustedProvider(Base):
    """Tecnico de confianza de un hogar: lo agrega la persona (nombre, telefono, si es WhatsApp o linea normal y que equipos le arregla).
    Va con una fila propia en service_providers (source = confianza) que nunca sale en las busquedas de otros hogares ni se verifica."""
    __tablename__ = "trusted_providers"
    __table_args__ = (UniqueConstraint("organization_id", "phone_e164", name="uq_trusted_org_phone"),)
    id: Mapped[uuid.UUID] = pk()
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    provider_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("service_providers.id"))
    name: Mapped[str] = mapped_column(String(120))
    phone_e164: Mapped[str] = mapped_column(String(20))
    is_whatsapp: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    asset_ids: Mapped[list] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))  # equipos que atiende (vacio = todos)
    created_at: Mapped[datetime] = now()


class ProviderSearch(Base):
    """Cada busqueda en el mapa por ciudad y especialidad. La clave unica evita repetirla (y volver a pagar)."""
    __tablename__ = "provider_searches"
    id: Mapped[uuid.UUID] = pk()
    key: Mapped[str] = mapped_column(String(200), unique=True)  # ciudad|especialidad
    city: Mapped[str] = mapped_column(String(120))
    specialty: Mapped[str] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(String(20))  # buscando | lista | error
    results: Mapped[int] = mapped_column(Integer, default=0)
    new_providers: Mapped[int] = mapped_column(Integer, default=0)
    detail: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = now()


class ServiceRequest(Base):
    """Solicitud de servicio: viene de una tarea de Cuidado o la abre la persona por su cuenta ('libre').
    status: borrador | buscando | lista | sin_respuesta | agendada | terminada | cancelada
    route: tecnico (va a la casa) | fabricante (centro de servicio)"""
    __tablename__ = "service_requests"
    id: Mapped[uuid.UUID] = pk()
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    property_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("properties.id"))
    asset_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("equipment_assets.id", ondelete="SET NULL"), index=True)
    care_task_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("care_tasks.id", ondelete="SET NULL"), index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    origin: Mapped[str] = mapped_column(String(10))  # tarea | libre
    route: Mapped[str] = mapped_column(String(12), default="tecnico")
    equipment_label: Mapped[str | None] = mapped_column(String(200))
    symptom: Mapped[str | None] = mapped_column(Text)
    scope_text: Mapped[str | None] = mapped_column(Text)
    specialty: Mapped[str | None] = mapped_column(String(40))
    urgency: Mapped[str] = mapped_column(String(12), default="semana")  # hoy | semana | sin_prisa
    safety_alert: Mapped[str | None] = mapped_column(String(20))  # gas | chispas | humo | quemado | agua_electricidad
    safety_acknowledged: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    contact_phone: Mapped[str | None] = mapped_column(String(20))  # solo para la ruta del fabricante, con consentimiento
    status: Mapped[str] = mapped_column(String(14), default="borrador", index=True)
    zone_city: Mapped[str | None] = mapped_column(String(120))
    zone_colony: Mapped[str | None] = mapped_column(String(120))
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    radius_km: Mapped[int] = mapped_column(Integer, default=15, server_default=text("15"))
    target_quotes: Mapped[int] = mapped_column(Integer, default=5, server_default=text("5"))
    max_wait_hours: Mapped[int | None] = mapped_column(Integer)  # tiempo maximo que la persona espera cotizaciones (horas); sin dato, el de la configuracion
    chosen_quote_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    trusted_provider_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))  # si la persona pidio la cotizacion a su tecnico de confianza
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    line_feedback: Mapped[bool | None] = mapped_column(Boolean)  # la persona dijo si la linea del fabricante le funciono
    created_at: Mapped[datetime] = now()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ServiceCall(Base):
    """Una llamada hecha por Porfa (a un tecnico o al fabricante). Solo uso interno: transcripcion y grabacion
    contienen datos de terceros y nunca se entregan a las personas usuarias."""
    __tablename__ = "service_calls"
    id: Mapped[uuid.UUID] = pk()
    request_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("service_requests.id", ondelete="CASCADE"), index=True)
    provider_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("service_providers.id"))
    purpose: Mapped[str] = mapped_column(String(12))  # cotizar | agendar | recordatorio | fabricante
    label: Mapped[str | None] = mapped_column(String(20))  # "Técnico 3"
    distance_km: Mapped[float | None] = mapped_column(Float)
    attempt: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(14), default="en_cola")  # en_cola | llamando | completada | sin_respuesta | rechazo | error
    channel: Mapped[str] = mapped_column(String(10), default="telefono", server_default="telefono")  # telefono | whatsapp
    reply_by: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # WhatsApp: si no contesta antes de esta hora, se llama
    scheduled_for: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # solo la voz falsa lo usa
    retell_call_id: Mapped[str | None] = mapped_column(String(80), unique=True)
    duration_s: Mapped[int | None] = mapped_column(Integer)
    cost_usd: Mapped[float | None] = mapped_column(Float)
    transcript: Mapped[str | None] = mapped_column(Text)
    recording_key: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = now()


class ServiceQuote(Base):
    """Lo que dijo un tecnico por telefono, ya estructurado. Es lo unico que ve la persona: sin nombre ni contacto."""
    __tablename__ = "service_quotes"
    id: Mapped[uuid.UUID] = pk()
    request_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("service_requests.id", ondelete="CASCADE"), index=True)
    provider_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("service_providers.id"))
    call_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("service_calls.id"))
    label: Mapped[str] = mapped_column(String(20))  # "Técnico 1"
    rating: Mapped[float | None] = mapped_column(Float)
    reviews: Mapped[int | None] = mapped_column(Integer)
    distance_km: Mapped[float | None] = mapped_column(Float)
    scope_quoted: Mapped[str | None] = mapped_column(Text)
    includes: Mapped[list] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    excludes: Mapped[list] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    price_min: Mapped[float | None] = mapped_column(Float)
    price_max: Mapped[float | None] = mapped_column(Float)
    price_type: Mapped[str | None] = mapped_column(String(30))  # fijo | rango | solo_revision | revision_mas_reparacion
    visit_fee: Mapped[float | None] = mapped_column(Float)
    availability: Mapped[list] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))  # [{date, window}]
    warranty_days: Mapped[int | None] = mapped_column(Integer)
    invoice: Mapped[bool | None] = mapped_column(Boolean)
    payment_methods: Mapped[list] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    matches: Mapped[str | None] = mapped_column(String(10))  # igual | parcial | distinto
    summary: Mapped[str | None] = mapped_column(Text)
    declined: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))  # el tecnico no pudo o no contesto al agendar
    excerpt: Mapped[str | None] = mapped_column(Text)  # lo que dijo el tecnico sobre trabajo y precio, sin nombres ni datos
    confidence: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = now()
    __table_args__ = (Index("uq_quote_request_provider", "request_id", "provider_id", unique=True),)


class ServiceAppointment(Base):
    """Cita acordada: con un tecnico (a domicilio) o con el fabricante (casi siempre en un centro de servicio).
    status: por_confirmar | confirmada | por_reprogramar | cancelada | realizada"""
    __tablename__ = "service_appointments"
    id: Mapped[uuid.UUID] = pk()
    request_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("service_requests.id", ondelete="CASCADE"), index=True)
    quote_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("service_quotes.id"))
    provider_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("service_providers.id"))
    provider_kind: Mapped[str] = mapped_column(String(10))  # tecnico | fabricante
    location_type: Mapped[str] = mapped_column(String(10), default="domicilio")  # domicilio | centro
    center_name: Mapped[str | None] = mapped_column(String(200))
    center_address: Mapped[str | None] = mapped_column(String(300))
    folio: Mapped[str | None] = mapped_column(String(60))
    bring: Mapped[list] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    requested_slot: Mapped[dict | None] = mapped_column(JSONB)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16), default="por_confirmar")
    registered_by_user: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    proposal_round: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))  # veces que el tecnico propuso otra hora
    proposed_slot: Mapped[dict | None] = mapped_column(JSONB)  # {date, start_hour, end_hour}
    reminder_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    share_phone: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    service_rating: Mapped[int | None] = mapped_column(SmallInteger)  # 1 a 5: como califico la persona la atencion
    rating_comment: Mapped[str | None] = mapped_column(String(300))
    rated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    access_notes: Mapped[str | None] = mapped_column(String(300))  # como se entra (caseta, registro, INE...); lo escribe la persona
    visit_person: Mapped[str | None] = mapped_column(String(120))  # nombre de pila de quien ira a la visita (lo dice el tecnico al confirmar)
    address_shared_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # el tecnico inicio el trabajo con el pase de visita
    final_cost: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[datetime] = now()


class VisitPass(Base):
    """Enlace de un solo uso para que el tecnico vea la visita e inicie el trabajo. Solo se guardan hashes: ni el enlace ni la clave
    de quien lo abrio se pueden recuperar de la base."""
    __tablename__ = "visit_passes"
    id: Mapped[uuid.UUID] = pk()
    appointment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("service_appointments.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    claim_hash: Mapped[str | None] = mapped_column(String(64))  # clave que recibe quien lo abre primero; sin ella nadie mas lo ve
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Llegada verificada: el tecnico esta cerca del domicilio y se tomo una selfie que Didit compara con la de su verificacion.
    near_ok: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    near_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    near_distance_m: Mapped[float | None] = mapped_column(Float)
    face_state: Mapped[str | None] = mapped_column(String(12))  # enviada | aprobada | rechazada
    face_mode: Mapped[str | None] = mapped_column(String(6))  # auth (compara con su cara guardada) | kyc (aun no tenia una: se verifica de cero)
    face_session_id: Mapped[str | None] = mapped_column(String(100), index=True)
    face_link: Mapped[str | None] = mapped_column(String(500))
    face_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    face_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    # PIN de la visita: 6 digitos que la persona ve en su pantalla y le da al tecnico al llegar. Dura lo que el pase (se guarda en claro para poder mostrarlo).
    pin: Mapped[str | None] = mapped_column(String(6))
    pin_ok: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    pin_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    created_at: Mapped[datetime] = now()


class Consent(Base):
    """Permisos dados por la persona, con la version del texto que acepto."""
    __tablename__ = "consents"
    id: Mapped[uuid.UUID] = pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    request_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("service_requests.id", ondelete="SET NULL"))
    type: Mapped[str] = mapped_column(String(40))  # llamar_en_su_nombre | compartir_datos_para_visita | compartir_datos_con_fabricante
    text_version: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = now()


class ManufacturerServiceLine(Base):
    """Linea de servicio de una marca. Solo se llama si status == 'verificada' (la verifica una persona)."""
    __tablename__ = "manufacturer_service_lines"
    id: Mapped[uuid.UUID] = pk()
    brand_key: Mapped[str] = mapped_column(String(80), unique=True)
    brand: Mapped[str] = mapped_column(String(120))
    phone_e164: Mapped[str | None] = mapped_column(String(20))  # vacio cuando se busco y no se encontro (status sin_resultado)
    hours: Mapped[str | None] = mapped_column(String(200))
    channel: Mapped[str] = mapped_column(String(20), default="telefono", server_default="telefono")
    requires_account_holder: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    data_requested: Mapped[list] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    source: Mapped[str | None] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(14), default="por_verificar", server_default="por_verificar")  # por_verificar | verificada | descartada | sin_resultado
    found_by: Mapped[str | None] = mapped_column(String(10))  # ia | admin
    found_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # cuando se busco (sirve para no repetir la busqueda cada vez)
    confirmed_count: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))  # personas a las que les contestaron en esa linea
    wrong_count: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))  # personas que dijeron que no era esa linea
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = now()


class EmailOutbox(Base):
    """Cola y bitacora de correos. Un correo se registra una sola vez (dedupe_key) y se envia despues, fuera de la peticion.
    Solo guarda ids y datos cortos del contexto: nunca direccion exacta, telefonos de terceros ni transcripciones.
    category: servicio | cuenta | recordatorios | comercial | interno. status: pendiente | enviado | omitido | fallido."""
    __tablename__ = "email_outbox"
    id: Mapped[uuid.UUID] = pk()
    dedupe_key: Mapped[str] = mapped_column(String(200), unique=True)
    template: Mapped[str] = mapped_column(String(40))
    category: Mapped[str] = mapped_column(String(14))
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    to_email: Mapped[str | None] = mapped_column(String(320))  # solo para correos internos o de prueba; los demas usan el correo del usuario
    context: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    status: Mapped[str] = mapped_column(String(10), default="pendiente", server_default="pendiente", index=True)
    reason: Mapped[str | None] = mapped_column(String(200))
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    not_before: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = now()


class EmailPreference(Base):
    """Avisos opcionales. Los de servicio y de cuenta no se pueden apagar: son parte de lo que la persona pidio."""
    __tablename__ = "email_preferences"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    recordatorios: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    comercial: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class EmailSuppression(Base):
    """Correos a los que no se vuelve a escribir (rebote, queja o baja total)."""
    __tablename__ = "email_suppressions"
    email: Mapped[str] = mapped_column(String(320), primary_key=True)  # en minusculas
    reason: Mapped[str] = mapped_column(String(20))  # rebote | queja | baja
    created_at: Mapped[datetime] = now()


class WhatsappMessage(Base):
    """Cada mensaje de WhatsApp con un tecnico (salida o entrada). Solo uso interno: nunca se entrega a las personas usuarias."""
    __tablename__ = "whatsapp_messages"
    id: Mapped[uuid.UUID] = pk()
    direction: Mapped[str] = mapped_column(String(3))  # sal | ent
    phone_e164: Mapped[str] = mapped_column(String(20), index=True)
    provider_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("service_providers.id", ondelete="SET NULL"))
    call_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("service_calls.id", ondelete="SET NULL"), index=True)
    kind: Mapped[str] = mapped_column(String(14))  # cotizar | aclarar | gracias | agendar | direccion | recordatorio | cancelar | baja | entrante | verificacion
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), index=True)  # en_cola | enviado | fallido | omitido | recibido
    reason: Mapped[str | None] = mapped_column(String(200))
    cold: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))  # primer mensaje a alguien que nunca nos ha escrito
    external_id: Mapped[str | None] = mapped_column(String(120), unique=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    ventana: Mapped[str] = mapped_column(String(12), default="comercial", server_default="comercial")  # horario en que puede salir: comercial | comida (ver call_policy)
    not_before: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = now()


class ProviderVerification(Base):
    """Verificacion de identidad de un tecnico antes de darle la direccion. Guarda solo el resultado: ni fotos ni documentos.
    state: esperando_contacto | enviada | en_proceso | en_revision | aprobada | rechazada | vencida"""
    __tablename__ = "provider_verifications"
    id: Mapped[uuid.UUID] = pk()
    provider_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("service_providers.id", ondelete="CASCADE"), index=True)
    appointment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("service_appointments.id", ondelete="SET NULL"), index=True)
    state: Mapped[str] = mapped_column(String(18), default="esperando_contacto")
    channel: Mapped[str | None] = mapped_column(String(10))  # whatsapp | sms: por donde se le mando el enlace
    contact_e164: Mapped[str | None] = mapped_column(String(20))  # el numero que el tecnico dio (o al que nos contesto) para recibir el enlace
    contact_source: Mapped[str | None] = mapped_column(String(10))  # whatsapp | llamada | cliente
    contact_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # cuando acepto recibirlo
    session_id: Mapped[str | None] = mapped_column(String(80), index=True)
    link: Mapped[str | None] = mapped_column(String(500))  # enlace de un solo uso; se borra al terminar
    last_event_id: Mapped[str | None] = mapped_column(String(80))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = now()


class Subscription(Base):
    """El plan de pago de un hogar. Sin fila (o con status 'cancelada') el hogar esta en Free.
    plan: plus | concierge. interval: month | year. status: activa | pago_pendiente | cancelada."""
    __tablename__ = "subscriptions"
    id: Mapped[uuid.UUID] = pk()
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), unique=True)
    plan: Mapped[str] = mapped_column(String(12))
    interval: Mapped[str] = mapped_column(String(5))
    status: Mapped[str] = mapped_column(String(14), default="activa", server_default=text("'activa'"))
    stripe_subscription_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    price_lookup_key: Mapped[str | None] = mapped_column(String(60))
    current_period_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    current_period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    invoices_paid: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))  # para repartir los creditos del plan mensual
    created_at: Mapped[datetime] = now()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Purchase(Base):
    """Un cobro: recarga de creditos (una sola vez) o la factura de un plan. Es el puente entre Stripe y lo que recibe la persona.
    kind: creditos | plan. status: pendiente | pagada | fallida | vencida. method: card | oxxo."""
    __tablename__ = "purchases"
    id: Mapped[uuid.UUID] = pk()
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(10), default="pendiente", server_default=text("'pendiente'"), index=True)
    method: Mapped[str | None] = mapped_column(String(6))
    quantity: Mapped[int | None] = mapped_column(Integer)  # creditos comprados
    price_lookup_key: Mapped[str | None] = mapped_column(String(60))
    amount_cents: Mapped[int | None] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3), default="mxn", server_default=text("'mxn'"))
    stripe_session_id: Mapped[str | None] = mapped_column(String(100), unique=True)
    stripe_payment_intent: Mapped[str | None] = mapped_column(String(100), index=True)
    stripe_invoice_id: Mapped[str | None] = mapped_column(String(100), unique=True)
    voucher_url: Mapped[str | None] = mapped_column(String(500))  # ficha de OXXO
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = now()


class CreditLot(Base):
    """Un bloque de creditos con su fecha de vencimiento. source: compra | plan | regalo | ajuste.
    Se gastan primero los que vencen antes."""
    __tablename__ = "credit_lots"
    id: Mapped[uuid.UUID] = pk()
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    source: Mapped[str] = mapped_column(String(8))
    amount: Mapped[int] = mapped_column(Integer)
    remaining: Mapped[int] = mapped_column(Integer)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    purchase_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("purchases.id", ondelete="SET NULL"), unique=True)
    subscription_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("subscriptions.id", ondelete="SET NULL"))
    note: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = now()


class CreditMovement(Base):
    """El libro de creditos: cada cambio de saldo, con su porque. delta > 0 entra, delta < 0 sale.
    kind: ingreso | uso | devolucion | vencimiento. Una solicitud puede tener usos y devoluciones."""
    __tablename__ = "credit_movements"
    id: Mapped[uuid.UUID] = pk()
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    lot_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("credit_lots.id", ondelete="CASCADE"), index=True)
    request_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("service_requests.id", ondelete="SET NULL"), index=True)
    encargo_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("encargos.id", ondelete="SET NULL"), index=True)  # lo que cuesta un encargo de Porfa
    kind: Mapped[str] = mapped_column(String(12))
    delta: Mapped[int] = mapped_column(Integer)  # en PIEZAS: 1 credito = 2 piezas
    note: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = now()


class StripeEvent(Base):
    """Avisos de Stripe ya procesados: Stripe puede mandar el mismo aviso varias veces."""
    __tablename__ = "stripe_events"
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    type: Mapped[str] = mapped_column(String(80))
    processed_at: Mapped[datetime] = now()


class PushSubscription(Base):
    """Un dispositivo (navegador o app instalada) de una persona que acepto recibir notificaciones."""
    __tablename__ = "push_subscriptions"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    endpoint: Mapped[str] = mapped_column(Text, unique=True)
    p256dh: Mapped[str] = mapped_column(String(200))
    auth: Mapped[str] = mapped_column(String(100))
    user_agent: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_ok_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Contacto(Base):
    """Contacto de confianza por encargo: Porfa le escribe o le marca primero. categoria: citas | servicios | planes | empresas."""
    __tablename__ = "contactos"
    id: Mapped[uuid.UUID] = pk()
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    categoria: Mapped[str] = mapped_column(String(12))
    tipo: Mapped[str] = mapped_column(String(60))
    nombre: Mapped[str] = mapped_column(String(120))
    pais: Mapped[str] = mapped_column(String(2), default="MX", server_default=text("'MX'"))  # MX +52 | CO +57
    telefono_e164: Mapped[str] = mapped_column(String(20))
    canal: Mapped[str] = mapped_column(String(10), default="whatsapp", server_default=text("'whatsapp'"))  # whatsapp | llamada
    con_quien: Mapped[str | None] = mapped_column(String(120))
    notas: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = now()


class Familiar(Base):
    """Persona o mascota de la familia, para pedidos como 'sacale cita a Sofi' o 'bano para Luna'."""
    __tablename__ = "familiares"
    id: Mapped[uuid.UUID] = pk()
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    clase: Mapped[str] = mapped_column(String(10))  # persona | mascota
    nombre: Mapped[str] = mapped_column(String(80))
    detalle: Mapped[str | None] = mapped_column(String(60))  # parentesco (hija, esposo...) o tipo de mascota (perro, gato...)
    raza: Mapped[str | None] = mapped_column(String(60))
    edad: Mapped[str | None] = mapped_column(String(20))
    notas: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = now()


class Preferencia(Base):
    """Preferencias de la persona: recordatorios, tope de gasto y como prefiere pedir."""
    __tablename__ = "preferencias"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    recordar_dia_antes: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    recordar_hora_antes: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    tope_gasto: Mapped[int] = mapped_column(Integer, default=800, server_default=text("800"))
    forma_pedir: Mapped[str] = mapped_column(String(8), default="paso", server_default=text("'paso'"))  # paso | rapido
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Encargo(Base):
    """Lo que la persona le pide a Porfa. tipo: cita | servicio | plan | empresa.
    estado: borrador | preguntando | respuesta | confirmando | listo | cancelado.
    modo: contacto (a su contacto de confianza) | busca (Porfa busca y ensena 3) | numero (la persona da el numero) | yo (la persona lo manda)."""
    __tablename__ = "encargos"
    id: Mapped[uuid.UUID] = pk()
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    tipo: Mapped[str] = mapped_column(String(10))
    subtipo: Mapped[str | None] = mapped_column(String(60))
    que: Mapped[str] = mapped_column(Text)
    familiar_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("familiares.id", ondelete="SET NULL"))
    modo: Mapped[str] = mapped_column(String(10), default="contacto")
    contacto_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("contactos.id", ondelete="SET NULL"))
    destino_nombre: Mapped[str | None] = mapped_column(String(120))
    destino_telefono: Mapped[str | None] = mapped_column(String(20))
    cuando_texto: Mapped[str | None] = mapped_column(String(120))
    property_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("properties.id", ondelete="SET NULL"))
    estado: Mapped[str] = mapped_column(String(12), default="borrador", index=True)
    vueltas: Mapped[list] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))  # cada respuesta: resumen, precio, incluye, horarios, transcripcion, siguiente
    resultado: Mapped[dict | None] = mapped_column(JSONB)  # cuando queda listo: titulo, lugar, inicio, fin, folio
    inicio: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    fin: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    mandato_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # cuando la persona dio el OK
    creditos: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))  # PIEZAS apartadas (1 credito = 2 piezas); lo que se muestra es creditos = piezas / 2
    detalles: Mapped[str | None] = mapped_column(Text)  # respuestas de la persona a las preguntas previas (personas, horarios, etc.)
    destino_canal: Mapped[str | None] = mapped_column(String(10))  # por donde se le habla al negocio: whatsapp | llamada (lo escoge la persona o lo verifica Porfa; no se prueba un canal y luego el otro)
    nota_operador: Mapped[str | None] = mapped_column(Text)
    charla: Mapped[str | None] = mapped_column(Text)  # lo que se ha dicho con el negocio en esta vuelta (WhatsApp o llamada)
    sin_leer: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))  # llego algo del negocio que aun no se interpreta
    dato_pendiente: Mapped[str | None] = mapped_column(Text)  # algo que el negocio pidio y Porfa no sabe: se le pregunta a la persona
    canal: Mapped[str | None] = mapped_column(String(10))  # whatsapp | llamada: por donde se esta hablando ahora
    intentos: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    contactado_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retell_call_id: Mapped[str | None] = mapped_column(String(80), index=True)
    created_at: Mapped[datetime] = now()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
