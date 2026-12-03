from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tkinter as tk
import unicodedata
from pathlib import Path
from tkinter import messagebox
from typing import Callable

try:
    import customtkinter as ctk
except ImportError:
    print("Falta instalar CustomTkinter. Ejecuta: pip install customtkinter")
    sys.exit(1)

try:
    from PIL import Image as PILImage  # type: ignore
except ImportError:
    PILImage = None


# ---------------------------------------------------------------------------
# Paleta Sponify — derivada del tono guinda del logo (#690E2D)
# Tokens semánticos (modo claro por defecto, modo oscuro suave opcional)
# diseñados con contraste WCAG AA (>= 4.5:1 texto, >= 3:1 bordes y controles).
# ---------------------------------------------------------------------------
BG_MAIN = ("#FAF6F7", "#1F171A")
BG_SIDEBAR = ("#F3EAEF", "#281D21")
BG_CARD = ("#FFFFFF", "#2D2126")
BG_CARD_HOVER = ("#F2E4E9", "#3B2B31")
BG_INPUT = ("#FFFFFF", "#241A1E")
BG_LOGO_PLATE = ("#FFFFFF", "#FFFFFF")

BORDER_SUBTLE = ("#DECBD2", "#523F46")
BORDER_INPUT = ("#8A6E78", "#A38891")  # >= 4.5:1 sobre BG_INPUT
FOCUS_RING = ("#690E2D", "#F0A3BC")    # Indicador visible de foco >= 3:1

ACCENT_PRIMARY = ("#690E2D", "#E68AA8")
ACCENT_PRIMARY_HOVER = ("#85153B", "#F0A3BC")
ACCENT_PRIMARY_TEXT = ("#FFFFFF", "#1F1015")
ACCENT_SOFT_BG = ("#F5E3E9", "#462532")
ACCENT_SOFT_TEXT = ("#690E2D", "#F5C2D3")

TEXT_PRIMARY = ("#231419", "#FAF5F7")
TEXT_SECONDARY = ("#5C434C", "#D6C4CA")
TEXT_PLACEHOLDER = ("#6E545D", "#B8A3AA")

TEXT_SUCCESS = ("#146C43", "#75D9A5")
BG_SUCCESS = ("#ECFDF3", "#1A3327")
BORDER_SUCCESS = ("#146C43", "#75D9A5")

TEXT_WARN = ("#92400E", "#FBBF24")
BG_WARN = ("#FFFBEB", "#362A17")
BORDER_WARN = ("#B45309", "#FBBF24")

TEXT_DANGER = ("#B42318", "#FCA5A5")
BG_ERROR = ("#FEF3F2", "#3D1D20")
BORDER_DANGER = ("#B42318", "#FCA5A5")

SCROLLBAR_THUMB = ("#A68993", "#8F747D")
SCROLLBAR_HOVER = ("#690E2D", "#E68AA8")

# Tokens para controles segmentados/pestañas (texto blanco garantizado >= 5.4:1 en ambos modos)
SEG_TRACK = ("#82616D", "#3B2B31")
SEG_UNSELECTED = ("#82616D", "#3B2B31")
SEG_UNSELECTED_HOVER = ("#72505D", "#503942")
SEG_SELECTED = ("#690E2D", "#9E244D")
SEG_SELECTED_HOVER = ("#85153B", "#B82E5C")
SEG_TEXT = ("#FFFFFF", "#FFFFFF")


def _to_str(val) -> str:
    """Convierte átomos, bytes o cadenas de PySwip a str limpio."""
    if hasattr(val, "value"):
        val = val.value
    if isinstance(val, bytes):
        return val.decode("utf-8", errors="replace")
    return str(val)


def _strip_accents(text: str) -> str:
    """Elimina signos diacríticos (acentos, diéresis, tilde de la ñ) para normalizar búsquedas y átomos."""
    return "".join(
        ch for ch in unicodedata.normalize("NFKD", text) if unicodedata.category(ch) != "Mn"
    )


def _slugify_atom(text: str) -> str:
    """Convierte cualquier texto (con acentos, ñ o espacios) en un átomo válido de Prolog."""
    normalized = _strip_accents(text)
    slug = re.sub(r"[^a-z0-9]+", "_", normalized.lower()).strip("_")
    if not slug or not slug[0].isalpha():
        slug = f"item_{slug}" if slug else "item"
    return slug


def _escape_prolog_str(text: str) -> str:
    """Escapa barras invertidas y comillas simples para insertar cadenas seguras en Prolog."""
    return text.replace("\\", "\\\\").replace("'", "\\'")


def _quote_prolog_atom(atom: str) -> str:
    """Envuelve un átomo entre comillas simples seguras para Prolog (soporta caracteres del español)."""
    return f"'{_escape_prolog_str(atom)}'"


class PrologEngine:
    """Puente hacia `sponify_2.pl` usando PySwip con respaldo a `swipl` CLI."""

    def __init__(self, pl_path: Path):
        self.pl_path = pl_path
        self.backend: str = ""
        self._prolog = None
        self._load()

    def _load(self) -> None:
        if not self.pl_path.is_file():
            raise FileNotFoundError(
                f"No se encontró '{self.pl_path.name}' en:\n{self.pl_path.parent}\n\n"
                "Coloca sponify_2.pl en la misma carpeta que sponify_UI.py."
            )

        # Intento 1: PySwip (integración directa en memoria)
        try:
            from pyswip import Prolog  # type: ignore

            prolog = Prolog()
            prolog.consult(self.pl_path.as_posix())
            self._prolog = prolog
            self.backend = "PySwip (SWI-Prolog embebido)"
            return
        except Exception as pyswip_err:
            self._pyswip_error = str(pyswip_err)

        # Intento 2: Respaldo con ejecutable swipl en PATH
        if shutil.which("swipl"):
            self._prolog = None
            self.backend = "SWI-Prolog CLI (subprocess)"
            return

        raise RuntimeError(
            "No se pudo conectar con SWI-Prolog.\n\n"
            "1. Instala SWI-Prolog (64 bits) desde https://www.swi-prolog.org/\n"
            "2. Instala PySwip con: pip install pyswip\n"
            f"\nDetalle técnico: {getattr(self, '_pyswip_error', 'swipl no encontrado en PATH')}"
        )

    def reload(self) -> None:
        self._load()

    def _run_cli_json(self, prolog_goal: str):
        """Ejecuta una consulta en swipl CLI que imprime JSON UTF-8 a stdout."""
        goal = (
            "set_stream(current_output, encoding(utf8)), "
            "set_stream(user_error, encoding(utf8)), "
            f"use_module(library(http/json)), ({prolog_goal}), halt."
        )
        cmd = ["swipl", "-q", "-s", self.pl_path.as_posix(), "-g", goal]
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip() or "Error al ejecutar swipl.")
        output = proc.stdout.strip()
        return json.loads(output) if output else None

    def _assert_facts(self, facts: list[str], persist: bool = True) -> None:
        """Inserta hechos en Prolog en memoria (assertz) y opcionalmente los guarda en el .pl."""
        if self._prolog is not None:
            for fact in facts:
                self._prolog.assertz(fact)
        if persist:
            with self.pl_path.open("a", encoding="utf-8") as fh:
                fh.write("\n")
                for fact in facts:
                    fh.write(f"{fact}.\n")

    def add_song(self, title: str, genres: list[str], persist: bool = True) -> str:
        """Registra una nueva canción en la base de conocimiento Prolog."""
        song_id = _slugify_atom(title)
        existing_ids = {s["id"] for s in self.get_catalog()}
        if song_id in existing_ids:
            raise ValueError(f"Ya existe una canción con identificador '{song_id}'.")

        clean_genres = sorted({_slugify_atom(g) for g in genres if g.strip()})
        if not clean_genres:
            raise ValueError("Ingresa al menos un género válido.")

        safe_title = _escape_prolog_str(title.strip())
        facts = [f"cancion({song_id}, '{safe_title}')"]
        facts.extend(f"genero({song_id}, {g})" for g in clean_genres)
        self._assert_facts(facts, persist=persist)
        return song_id

    def add_profile(
        self,
        display_name: str,
        favorite_song_ids: list[str],
        preferred_genres: list[str],
        rejected_genres: list[str],
        persist: bool = True,
    ) -> str:
        """Registra un nuevo perfil con favoritas, preferencias y géneros rechazados."""
        person_id = _slugify_atom(display_name)
        existing_ids = {pid for pid, _ in self.get_profiles()}
        if person_id in existing_ids:
            raise ValueError(f"Ya existe un perfil con identificador '{person_id}'.")

        safe_name = _escape_prolog_str(display_name.strip())
        facts = [f"persona({person_id}, '{safe_name}')"]
        for cid in favorite_song_ids:
            facts.append(f"gusta({person_id}, {_quote_prolog_atom(cid)})")
        for g in sorted({_slugify_atom(x) for x in preferred_genres if x.strip()}):
            facts.append(f"prefiere_genero({person_id}, {g})")
        for g in sorted({_slugify_atom(x) for x in rejected_genres if x.strip()}):
            facts.append(f"rechaza_genero({person_id}, {g})")

        self._assert_facts(facts, persist=persist)
        return person_id

    def get_profiles(self) -> list[tuple[str, str]]:
        """Devuelve [(id_atom, nombre_legible), ...] de todas las personas."""
        if self._prolog is not None:
            rows = list(self._prolog.query("persona(Id, Nombre)"))
            return [(_to_str(r["Id"]), _to_str(r["Nombre"])) for r in rows]

        goal = (
            "findall(json{id:Id, nombre:Nombre}, persona(Id, Nombre), L), "
            "json_write_dict(current_output, L)"
        )
        data = self._run_cli_json(goal) or []
        return [(item["id"], item["nombre"]) for item in data]

    def get_catalog(self) -> list[dict]:
        """Devuelve todas las canciones con id, título y lista de géneros."""
        if self._prolog is not None:
            songs = list(self._prolog.query("cancion(Id, Titulo)"))
            catalog = []
            for s in songs:
                cid = _to_str(s["Id"])
                g_rows = list(self._prolog.query(f"genero({_quote_prolog_atom(cid)}, G)"))
                catalog.append(
                    {
                        "id": cid,
                        "titulo": _to_str(s["Titulo"]),
                        "generos": [_to_str(g["G"]) for g in g_rows],
                    }
                )
            return catalog

        goal = (
            "findall(json{id:Id, titulo:T, generos:Gs}, "
            "(cancion(Id, T), findall(G, genero(Id, G), Gs)), L), "
            "json_write_dict(current_output, L)"
        )
        return self._run_cli_json(goal) or []

    def get_profile_details(self, person_id: str) -> dict:
        """Obtiene favoritas, géneros inferidos, rechazados, mejores recomendaciones y otras candidatas."""
        q_pid = _quote_prolog_atom(person_id)
        if self._prolog is not None:
            favs = [
                _to_str(r["T"])
                for r in self._prolog.query(f"gusta({q_pid}, C), cancion(C, T)")
            ]
            pref_explicit = [
                _to_str(r["G"])
                for r in self._prolog.query(f"prefiere_genero({q_pid}, G)")
            ]
            rejected = [
                _to_str(r["G"])
                for r in self._prolog.query(f"rechaza_genero({q_pid}, G)")
            ]
            inferred_res = list(self._prolog.query(f"generos_de_interes({q_pid}, Gs)"))
            inferred = [_to_str(g) for g in inferred_res[0]["Gs"]] if inferred_res else []

            scored_rows = list(
                self._prolog.query(
                    f"puntuacion_cancion({q_pid}, C, P), P > 0, cancion(C, T)"
                )
            )
            candidates = []
            for r in scored_rows:
                cid = _to_str(r["C"])
                g_rows = list(self._prolog.query(f"genero({_quote_prolog_atom(cid)}, G)"))
                candidates.append(
                    {
                        "id": cid,
                        "titulo": _to_str(r["T"]),
                        "puntos": int(r["P"]),
                        "generos": [_to_str(g["G"]) for g in g_rows],
                    }
                )
            candidates.sort(key=lambda x: (-x["puntos"], x["titulo"]))
            max_pts = candidates[0]["puntos"] if candidates else 0
            top = [c for c in candidates if c["puntos"] == max_pts] if max_pts > 0 else []
            others = [c for c in candidates if c["puntos"] < max_pts]
            return {
                "favoritas": favs,
                "prefiere_explicito": pref_explicit,
                "generos_interes": inferred,
                "generos_rechazados": rejected,
                "max_puntos": max_pts,
                "mejores": top,
                "otras_candidatas": others,
            }

        goal = (
            f"findall(T, (gusta({q_pid}, C), cancion(C, T)), Favs), "
            f"findall(G, prefiere_genero({q_pid}, G), Prefs), "
            f"findall(G, rechaza_genero({q_pid}, G), Rej), "
            f"generos_de_interes({q_pid}, Inf), "
            f"findall(json{{id:C, titulo:T, puntos:P, generos:Gs}}, "
            f"(puntuacion_cancion({q_pid}, C, P), P > 0, cancion(C, T), findall(G, genero(C, G), Gs)), Cands), "
            "json_write_dict(current_output, json{favoritas:Favs, prefiere_explicito:Prefs, "
            "generos_interes:Inf, generos_rechazados:Rej, candidatas:Cands})"
        )
        data = self._run_cli_json(goal) or {}
        candidates = data.get("candidatas", [])
        candidates.sort(key=lambda x: (-x["puntos"], x["titulo"]))
        max_pts = candidates[0]["puntos"] if candidates else 0
        top = [c for c in candidates if c["puntos"] == max_pts] if max_pts > 0 else []
        others = [c for c in candidates if c["puntos"] < max_pts]
        return {
            "favoritas": data.get("favoritas", []),
            "prefiere_explicito": data.get("prefiere_explicito", []),
            "generos_interes": data.get("generos_interes", []),
            "generos_rechazados": data.get("generos_rechazados", []),
            "max_puntos": max_pts,
            "mejores": top,
            "otras_candidatas": others,
        }

    def raw_query(self, query_str: str) -> str:
        """Ejecuta una consulta Prolog arbitraria para la consola integrada."""
        q = query_str.strip().rstrip(".")
        if not q:
            return "Escribe una consulta, por ejemplo: recomendar(salvador, Titulos)"

        if self._prolog is not None:
            try:
                results = list(self._prolog.query(q))
                if not results:
                    return "false."
                lines = []
                for idx, sol in enumerate(results, start=1):
                    if not sol:
                        lines.append("true.")
                    else:
                        formatted = ", ".join(
                            f"{k} = {[_to_str(i) for i in v] if isinstance(v, list) else _to_str(v)}"
                            for k, v in sol.items()
                        )
                        lines.append(f"[{idx}] {formatted}")
                return "\n".join(lines)
            except Exception as err:
                return f"Error de consulta: {err}"

        goal = (
            "set_stream(current_input, encoding(utf8)), "
            "set_stream(current_output, encoding(utf8)), "
            "set_stream(user_error, encoding(utf8)), "
            "catch(("
            "read_term(current_input, Goal, [variable_names(VNs)]), "
            "( VNs == [] -> (call(Goal) -> true ; writeln(false)) "
            "; findall(VNs, call(Goal), Sols), "
            "  ( Sols == [] -> writeln(false) "
            "  ; forall(nth1(I, Sols, S), ("
            "      write('['), write(I), write('] '), "
            "      forall(member(Name=Val, S), (write(Name), write(' = '), write(Val), write('  '))), "
            "      nl"
            "    ))"
            "  )"
            ")"
            "), Err, (print_message(error, Err), halt(1))), halt."
        )
        cmd = ["swipl", "-q", "-s", self.pl_path.as_posix(), "-g", goal]
        proc = subprocess.run(
            cmd,
            input=f"{q}.\n",
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
        out = "\n".join(part for part in (proc.stdout.strip(), proc.stderr.strip()) if part)
        return out or "true."


# ---------------------------------------------------------------------------
# Campo de formulario accesible con validación post-interacción
# Principios aplicados:
# - Etiqueta visible persistente + pista arriba del input (nunca solo placeholder)
# - Proximidad de Gestalt (margen menor dentro del grupo, mayor entre grupos)
# - Validación al salir del campo (FocusOut) tras editar o al enviar, nunca prematura
# - Limpieza inmediata del error al corregir (KeyRelease) + foco visible de alto contraste
# ---------------------------------------------------------------------------
class ValidatedField:
    def __init__(
        self,
        parent: ctk.CTkBaseClass,
        label: str,
        hint: str,
        placeholder: str = "",
        required: bool = False,
        validator: Callable[[str], str | None] | None = None,
    ) -> None:
        self.required = required
        self.validator = validator
        self.touched = False
        self.blurred = False
        self.has_error = False

        self.group = ctk.CTkFrame(parent, fg_color="transparent")
        self.group.pack(fill="x", padx=18, pady=(0, 14))

        label_text = f"{label} *" if required else label
        self.label_widget = ctk.CTkLabel(
            self.group,
            text=label_text,
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        )
        self.label_widget.pack(anchor="w", pady=(0, 2))

        self.hint_widget = ctk.CTkLabel(
            self.group,
            text=hint,
            font=ctk.CTkFont(size=11),
            text_color=TEXT_SECONDARY,
            anchor="w",
            wraplength=640,
            justify="left",
        )
        self.hint_widget.pack(anchor="w", pady=(0, 5))

        self.entry = ctk.CTkEntry(
            self.group,
            placeholder_text=placeholder,
            placeholder_text_color=TEXT_PLACEHOLDER,
            height=40,
            corner_radius=8,
            fg_color=BG_INPUT,
            border_color=BORDER_INPUT,
            border_width=2,
            text_color=TEXT_PRIMARY,
            font=ctk.CTkFont(size=13),
        )
        self.entry.pack(fill="x")

        # Espacio reservado para el mensaje de error (evita saltos bruscos de layout)
        self.error_label = ctk.CTkLabel(
            self.group,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=TEXT_DANGER,
            anchor="w",
            wraplength=640,
            justify="left",
            height=18,
        )
        self.error_label.pack(anchor="w", pady=(3, 0))

        self.entry.bind("<FocusIn>", self._on_focus_in, add="+")
        self.entry.bind("<FocusOut>", self._on_focus_out, add="+")
        self.entry.bind("<KeyRelease>", self._on_key_release, add="+")

    def get(self) -> str:
        return self.entry.get().strip()

    def focus(self) -> None:
        self.entry.focus_set()

    def reset(self) -> None:
        self.entry.delete(0, "end")
        self.touched = False
        self.blurred = False
        self.has_error = False
        self.error_label.configure(text="")
        self.entry.configure(border_color=BORDER_INPUT, fg_color=BG_INPUT)

    def _compute_error(self) -> str | None:
        value = self.get()
        if self.required and not value:
            return "Este campo es obligatorio."
        if self.validator is not None:
            return self.validator(value)
        return None

    def _apply_state(self, error_msg: str | None, show_valid: bool = False) -> bool:
        if error_msg:
            self.has_error = True
            self.error_label.configure(text=f"✕ Error: {error_msg}")
            self.entry.configure(border_color=BORDER_DANGER, fg_color=BG_ERROR)
            return False

        self.has_error = False
        self.error_label.configure(text="")
        border = BORDER_SUCCESS if (show_valid and self.get()) else BORDER_INPUT
        self.entry.configure(border_color=border, fg_color=BG_INPUT)
        return True

    def validate(self, force: bool = True) -> bool:
        if force:
            self.touched = True
            self.blurred = True
        return self._apply_state(self._compute_error(), show_valid=self.blurred)

    def _on_focus_in(self, _event) -> None:
        if not self.has_error:
            self.entry.configure(border_color=FOCUS_RING)

    def _on_focus_out(self, _event) -> None:
        self.blurred = True
        if self.touched or self.has_error:
            self._apply_state(self._compute_error(), show_valid=True)
        else:
            self.entry.configure(border_color=BORDER_INPUT, fg_color=BG_INPUT)

    def _on_key_release(self, event) -> None:
        if event.keysym in ("Tab", "Shift_L", "Shift_R", "Return"):
            return
        self.touched = True
        if self.has_error:
            # Limpia el error de inmediato en cuanto el usuario corrige el dato
            err = self._compute_error()
            if err is None:
                self.has_error = False
                self.error_label.configure(text="")
                self.entry.configure(border_color=FOCUS_RING, fg_color=BG_INPUT)
        elif self.blurred:
            err = self._compute_error()
            if err is None:
                self.entry.configure(border_color=FOCUS_RING, fg_color=BG_INPUT)


# ---------------------------------------------------------------------------
# Interfaz Gráfica Sponify (CustomTkinter)
# ---------------------------------------------------------------------------
class SponifyApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        ctk.set_appearance_mode("light")

        self.base_dir = Path(__file__).resolve().parent
        self.logos_dir = self.base_dir / "logos"
        self._image_refs: list[object] = []

        self.title("Sponify")
        self.geometry("1160x760")
        self.minsize(960, 650)
        self.configure(fg_color=BG_MAIN)
        self._set_window_icon()

        self.pl_path = self.base_dir / "sponify_2.pl"
        try:
            self.engine = PrologEngine(self.pl_path)
        except Exception as err:
            messagebox.showerror("Error al iniciar Sponify", str(err))
            self.destroy()
            return

        self.profiles = self.engine.get_profiles()
        self.catalog = self.engine.get_catalog()
        self.selected_profile_id = self.profiles[0][0] if self.profiles else ""
        self.profile_buttons: dict[str, ctk.CTkButton] = {}
        self.fav_checkbox_vars: dict[str, ctk.BooleanVar] = {}
        self._status_after_id: str | None = None

        self._build_layout()
        if self.selected_profile_id:
            self.select_profile(self.selected_profile_id)
        else:
            self._update_window_title()

    def _set_window_icon(self) -> None:
        """Usa logos/logo_sponify.png como icono de ventana cuando esté disponible."""
        icon_path = self.logos_dir / "logo_sponify.png"
        if not icon_path.is_file():
            return
        try:
            raw_icon = tk.PhotoImage(file=str(icon_path))
            scale = max(1, raw_icon.width() // 64)
            icon_img = raw_icon.subsample(scale, scale) if scale > 1 else raw_icon
            self._image_refs.append(icon_img)
            self.iconphoto(True, icon_img)
        except Exception:
            pass

    def _load_logo_image(self, filename: str, target_width: int, target_height: int):
        """Carga un PNG de `logos/` usando Pillow+CTkImage o respaldo nativo tk.PhotoImage."""
        logo_path = self.logos_dir / filename
        if not logo_path.is_file():
            return None

        if PILImage is not None:
            try:
                pil_img = PILImage.open(logo_path)
                ctk_img = ctk.CTkImage(
                    light_image=pil_img,
                    dark_image=pil_img,
                    size=(target_width, target_height),
                )
                self._image_refs.append(ctk_img)
                return ctk_img
            except Exception:
                pass

        try:
            raw = tk.PhotoImage(file=str(logo_path))
            factor = max(1, round(raw.width() / target_width))
            resized = raw.subsample(factor, factor) if factor > 1 else raw
            self._image_refs.append(resized)
            return resized
        except Exception:
            return None

    def _style_focus_entry(self, entry: ctk.CTkEntry) -> None:
        """Añade indicador de foco de alto contraste para entradas sin validador."""
        entry.bind("<FocusIn>", lambda _e: entry.configure(border_color=FOCUS_RING), add="+")
        entry.bind("<FocusOut>", lambda _e: entry.configure(border_color=BORDER_INPUT), add="+")

    def _update_window_title(self) -> None:
        """Actualiza el título de la ventana según la vista y perfil activos."""
        tab = self.tabs.get() if hasattr(self, "tabs") else "Recomendaciones"
        if tab == "Recomendaciones" and self.selected_profile_id:
            nombre = dict(self.profiles).get(self.selected_profile_id, self.selected_profile_id)
            self.title(f"Sponify — {tab} · {nombre}")
        else:
            self.title(f"Sponify — {tab}")

    def _show_status(self, message: str, kind: str = "success") -> None:
        """Muestra retroalimentación inline no bloqueante con icono y texto."""
        if self._status_after_id is not None:
            self.after_cancel(self._status_after_id)
            self._status_after_id = None

        styles = {
            "success": ("✓", BG_SUCCESS, BORDER_SUCCESS, TEXT_SUCCESS),
            "warn": ("⚠", BG_WARN, BORDER_WARN, TEXT_WARN),
            "error": ("✕", BG_ERROR, BORDER_DANGER, TEXT_DANGER),
        }
        icon, bg, border, fg = styles.get(kind, styles["success"])
        self.status_banner.configure(fg_color=bg, border_color=border)
        self.status_label.configure(text=f"{icon}  {message}", text_color=fg)
        self.status_close_btn.configure(text_color=fg)
        self.status_banner.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self._status_after_id = self.after(6500, self._hide_status)

    def _hide_status(self) -> None:
        if self._status_after_id is not None:
            self.after_cancel(self._status_after_id)
            self._status_after_id = None
        self.status_banner.grid_forget()

    def _on_theme_change(self, choice: str) -> None:
        mode = "dark" if choice == "Oscuro" else "light"
        ctk.set_appearance_mode(mode)

    def _build_layout(self) -> None:
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # ---- Barra lateral izquierda ----
        sidebar = ctk.CTkFrame(
            self,
            width=260,
            corner_radius=0,
            fg_color=BG_SIDEBAR,
            border_width=0,
        )
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)

        # Contenedor de marca con logo horizontal sobre base clara para mantener contraste > 12:1
        brand_card = ctk.CTkFrame(
            sidebar,
            fg_color=BG_LOGO_PLATE,
            border_width=1,
            border_color=BORDER_SUBTLE,
            corner_radius=12,
        )
        brand_card.pack(fill="x", padx=16, pady=(18, 10))

        h_logo = self._load_logo_image("logo_sponify_horizontal.png", 190, 66)
        if isinstance(h_logo, ctk.CTkImage):
            ctk.CTkLabel(brand_card, text="", image=h_logo).pack(padx=12, pady=(10, 6))
        elif h_logo is not None:
            tk.Label(brand_card, image=h_logo, bg="#FFFFFF", bd=0, highlightthickness=0).pack(
                padx=12, pady=(10, 6)
            )
        else:
            ctk.CTkLabel(
                brand_card,
                text="Sponify",
                font=ctk.CTkFont(size=24, weight="bold"),
                text_color="#690E2D",
            ).pack(padx=12, pady=(10, 4))

        ctk.CTkLabel(
            brand_card,
            text="Pony ITM · Motor Prolog",
            font=ctk.CTkFont(size=11, weight="bold"),
            fg_color="#F5E3E9",
            text_color="#690E2D",
            corner_radius=6,
            padx=10,
            pady=2,
        ).pack(pady=(0, 10))

        ctk.CTkLabel(
            sidebar,
            text="Perfiles registrados",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=TEXT_SECONDARY,
        ).pack(anchor="w", padx=18, pady=(10, 6))

        self.profiles_container = ctk.CTkScrollableFrame(
            sidebar,
            fg_color="transparent",
            scrollbar_button_color=SCROLLBAR_THUMB,
            scrollbar_button_hover_color=SCROLLBAR_HOVER,
        )
        self.profiles_container.pack(fill="both", expand=True, padx=10)
        self._render_profile_buttons()

        footer = ctk.CTkFrame(sidebar, fg_color="transparent")
        footer.pack(side="bottom", fill="x", padx=16, pady=16)

        ctk.CTkLabel(
            footer,
            text="Apariencia",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=TEXT_SECONDARY,
        ).pack(anchor="w", pady=(0, 4))

        self.theme_switch = ctk.CTkSegmentedButton(
            footer,
            values=["Claro", "Oscuro"],
            command=self._on_theme_change,
            fg_color=SEG_TRACK,
            selected_color=SEG_SELECTED,
            selected_hover_color=SEG_SELECTED_HOVER,
            unselected_color=SEG_UNSELECTED,
            unselected_hover_color=SEG_UNSELECTED_HOVER,
            text_color=SEG_TEXT,
            font=ctk.CTkFont(size=12, weight="bold"),
            height=34,
        )
        self.theme_switch.set("Claro")
        self.theme_switch.pack(fill="x", pady=(0, 10))

        ctk.CTkButton(
            footer,
            text="↻  Recargar sponify_2.pl",
            command=self._reload_prolog,
            fg_color=BG_CARD,
            hover_color=BG_CARD_HOVER,
            border_width=1,
            border_color=BORDER_INPUT,
            text_color=TEXT_PRIMARY,
            font=ctk.CTkFont(size=12, weight="bold"),
            height=38,
        ).pack(fill="x", pady=(0, 8))

        ctk.CTkLabel(
            footer,
            text=f"Motor: {self.engine.backend}",
            font=ctk.CTkFont(size=11),
            text_color=TEXT_SECONDARY,
            wraplength=220,
            justify="left",
        ).pack(anchor="w")

        # ---- Área principal ----
        main_area = ctk.CTkFrame(self, fg_color=BG_MAIN, corner_radius=0)
        main_area.grid(row=0, column=1, sticky="nsew", padx=22, pady=16)
        main_area.grid_rowconfigure(1, weight=1)
        main_area.grid_columnconfigure(0, weight=1)

        # Banner de estado inline (oculto hasta que haya un aviso)
        self.status_banner = ctk.CTkFrame(
            main_area,
            fg_color=BG_SUCCESS,
            border_width=1,
            border_color=BORDER_SUCCESS,
            corner_radius=10,
        )
        self.status_banner.grid_columnconfigure(0, weight=1)

        self.status_label = ctk.CTkLabel(
            self.status_banner,
            text="",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=TEXT_SUCCESS,
            anchor="w",
            wraplength=700,
            justify="left",
        )
        self.status_label.grid(row=0, column=0, sticky="w", padx=14, pady=9)

        self.status_close_btn = ctk.CTkButton(
            self.status_banner,
            text="✕",
            width=32,
            height=30,
            fg_color="transparent",
            hover_color=BG_CARD_HOVER,
            text_color=TEXT_SUCCESS,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._hide_status,
        )
        self.status_close_btn.grid(row=0, column=1, padx=(0, 8), pady=4)

        self.tabs = ctk.CTkTabview(
            main_area,
            fg_color=BG_MAIN,
            segmented_button_fg_color=SEG_TRACK,
            segmented_button_selected_color=SEG_SELECTED,
            segmented_button_selected_hover_color=SEG_SELECTED_HOVER,
            segmented_button_unselected_color=SEG_UNSELECTED,
            segmented_button_unselected_hover_color=SEG_UNSELECTED_HOVER,
            text_color=SEG_TEXT,
            command=self._update_window_title,
        )
        self.tabs.grid(row=1, column=0, sticky="nsew")

        self.tab_rec = self.tabs.add("Recomendaciones")
        self.tab_cat = self.tabs.add("Catálogo")
        self.tab_add = self.tabs.add("Agregar datos")
        self.tab_console = self.tabs.add("Consola Prolog")

        self._build_recommendations_tab()
        self._build_catalog_tab()
        self._build_add_tab()
        self._build_console_tab()

    def _render_profile_buttons(self) -> None:
        for widget in self.profiles_container.winfo_children():
            widget.destroy()
        self.profile_buttons.clear()

        for pid, nombre in self.profiles:
            btn = ctk.CTkButton(
                self.profiles_container,
                text=f"   {nombre}",
                anchor="w",
                height=40,
                corner_radius=8,
                fg_color="transparent",
                hover_color=BG_CARD_HOVER,
                text_color=TEXT_PRIMARY,
                font=ctk.CTkFont(size=14),
                command=lambda p=pid: self.select_profile(p),
            )
            btn.pack(fill="x", pady=3)
            self.profile_buttons[pid] = btn

    def _build_recommendations_tab(self) -> None:
        self.rec_scroll = ctk.CTkScrollableFrame(
            self.tab_rec,
            fg_color="transparent",
            scrollbar_button_color=SCROLLBAR_THUMB,
            scrollbar_button_hover_color=SCROLLBAR_HOVER,
        )
        self.rec_scroll.pack(fill="both", expand=True, padx=4, pady=4)

    def _build_catalog_tab(self) -> None:
        search_card = ctk.CTkFrame(
            self.tab_cat,
            fg_color=BG_CARD,
            border_width=1,
            border_color=BORDER_SUBTLE,
            corner_radius=12,
        )
        search_card.pack(fill="x", padx=6, pady=(6, 12))

        ctk.CTkLabel(
            search_card,
            text="Buscar en el catálogo",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w", padx=16, pady=(12, 2))

        ctk.CTkLabel(
            search_card,
            text="Filtra por título, identificador o género (ej. regional_mexicano, neverita).",
            font=ctk.CTkFont(size=11),
            text_color=TEXT_SECONDARY,
        ).pack(anchor="w", padx=16, pady=(0, 6))

        input_row = ctk.CTkFrame(search_card, fg_color="transparent")
        input_row.pack(fill="x", padx=16, pady=(0, 8))

        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._refresh_catalog_list())

        self.search_entry = ctk.CTkEntry(
            input_row,
            textvariable=self.search_var,
            placeholder_text="Escribe para filtrar canciones...",
            placeholder_text_color=TEXT_PLACEHOLDER,
            height=40,
            corner_radius=8,
            fg_color=BG_INPUT,
            border_color=BORDER_INPUT,
            border_width=2,
            text_color=TEXT_PRIMARY,
            font=ctk.CTkFont(size=13),
        )
        self.search_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self._style_focus_entry(self.search_entry)

        ctk.CTkButton(
            input_row,
            text="Limpiar",
            width=86,
            height=40,
            fg_color=BG_SIDEBAR,
            hover_color=BG_CARD_HOVER,
            border_width=1,
            border_color=BORDER_INPUT,
            text_color=TEXT_PRIMARY,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=lambda: self.search_var.set(""),
        ).pack(side="right")

        self.catalog_count_label = ctk.CTkLabel(
            search_card,
            text="",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=TEXT_SECONDARY,
        )
        self.catalog_count_label.pack(anchor="w", padx=16, pady=(0, 10))

        self.cat_scroll = ctk.CTkScrollableFrame(
            self.tab_cat,
            fg_color="transparent",
            scrollbar_button_color=SCROLLBAR_THUMB,
            scrollbar_button_hover_color=SCROLLBAR_HOVER,
        )
        self.cat_scroll.pack(fill="both", expand=True, padx=4, pady=4)
        self._refresh_catalog_list()

    def _build_add_tab(self) -> None:
        container = ctk.CTkScrollableFrame(
            self.tab_add,
            fg_color="transparent",
            scrollbar_button_color=SCROLLBAR_THUMB,
            scrollbar_button_hover_color=SCROLLBAR_HOVER,
        )
        container.pack(fill="both", expand=True, padx=6, pady=6)

        # ---- Formulario 1: Agregar canción ----
        song_card = ctk.CTkFrame(
            container,
            fg_color=BG_CARD,
            border_width=1,
            border_color=BORDER_SUBTLE,
            corner_radius=12,
        )
        song_card.pack(fill="x", pady=(4, 16), padx=4)

        ctk.CTkLabel(
            song_card,
            text="Agregar nueva canción al catálogo",
            font=ctk.CTkFont(size=17, weight="bold"),
            text_color=ACCENT_PRIMARY,
        ).pack(anchor="w", padx=18, pady=(16, 4))

        ctk.CTkLabel(
            song_card,
            text="Los campos marcados con * son obligatorios.",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_SECONDARY,
        ).pack(anchor="w", padx=18, pady=(0, 12))

        self.song_title_field = ValidatedField(
            song_card,
            label="Título de la canción",
            hint="Nombre visible de la canción en el catálogo.",
            placeholder="Ej. La Incondicional",
            required=True,
        )

        self.song_genres_field = ValidatedField(
            song_card,
            label="Géneros musicales",
            hint="Separa uno o más géneros con comas (se normalizan a átomos de Prolog).",
            placeholder="Ej. pop_latino, romantico, balada",
            required=True,
            validator=lambda v: (
                None if any(g.strip() for g in v.split(",")) else "Ingresa al menos un género válido."
            ),
        )

        self.persist_song_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            song_card,
            text="Guardar permanentemente en sponify_2.pl",
            variable=self.persist_song_var,
            text_color=TEXT_PRIMARY,
            fg_color=ACCENT_PRIMARY,
            hover_color=ACCENT_PRIMARY_HOVER,
            border_color=BORDER_INPUT,
            checkmark_color=ACCENT_PRIMARY_TEXT,
            font=ctk.CTkFont(size=13),
        ).pack(anchor="w", padx=18, pady=(2, 14))

        ctk.CTkButton(
            song_card,
            text="Guardar canción",
            height=42,
            corner_radius=8,
            fg_color=ACCENT_PRIMARY,
            hover_color=ACCENT_PRIMARY_HOVER,
            text_color=ACCENT_PRIMARY_TEXT,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._handle_add_song,
        ).pack(anchor="w", padx=18, pady=(0, 18))

        # ---- Formulario 2: Agregar perfil ----
        prof_card = ctk.CTkFrame(
            container,
            fg_color=BG_CARD,
            border_width=1,
            border_color=BORDER_SUBTLE,
            corner_radius=12,
        )
        prof_card.pack(fill="x", pady=(0, 8), padx=4)

        ctk.CTkLabel(
            prof_card,
            text="Agregar nuevo perfil de usuario",
            font=ctk.CTkFont(size=17, weight="bold"),
            text_color=ACCENT_PRIMARY,
        ).pack(anchor="w", padx=18, pady=(16, 4))

        ctk.CTkLabel(
            prof_card,
            text="Combina canciones favoritas, géneros preferidos y géneros rechazados para generar recomendaciones.",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_SECONDARY,
            wraplength=680,
            justify="left",
        ).pack(anchor="w", padx=18, pady=(0, 12))

        self.prof_name_field = ValidatedField(
            prof_card,
            label="Nombre de la persona",
            hint="Se usará para mostrar el perfil y generar su identificador en Prolog.",
            placeholder="Ej. Sofía",
            required=True,
        )

        self.prof_pref_field = ValidatedField(
            prof_card,
            label="Géneros preferidos (opcional)",
            hint="Separa varios géneros con comas.",
            placeholder="Ej. bolero, pop_latino",
            required=False,
        )

        self.prof_rej_field = ValidatedField(
            prof_card,
            label="Géneros rechazados (opcional)",
            hint="Las canciones que incluyan cualquiera de estos géneros serán excluidas.",
            placeholder="Ej. perreo, electronica",
            required=False,
        )

        ctk.CTkLabel(
            prof_card,
            text="Canciones favoritas (opcional)",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w", padx=18, pady=(2, 2))

        ctk.CTkLabel(
            prof_card,
            text="Marca las canciones que ya le gustan para inferir automáticamente sus géneros de interés.",
            font=ctk.CTkFont(size=11),
            text_color=TEXT_SECONDARY,
        ).pack(anchor="w", padx=18, pady=(0, 6))

        self.favs_frame = ctk.CTkScrollableFrame(
            prof_card,
            height=165,
            fg_color=BG_MAIN,
            border_width=1,
            border_color=BORDER_INPUT,
            corner_radius=8,
            scrollbar_button_color=SCROLLBAR_THUMB,
            scrollbar_button_hover_color=SCROLLBAR_HOVER,
        )
        self.favs_frame.pack(fill="x", padx=18, pady=(0, 12))
        self._refresh_favorite_checkboxes()

        self.persist_prof_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            prof_card,
            text="Guardar permanentemente en sponify_2.pl",
            variable=self.persist_prof_var,
            text_color=TEXT_PRIMARY,
            fg_color=ACCENT_PRIMARY,
            hover_color=ACCENT_PRIMARY_HOVER,
            border_color=BORDER_INPUT,
            checkmark_color=ACCENT_PRIMARY_TEXT,
            font=ctk.CTkFont(size=13),
        ).pack(anchor="w", padx=18, pady=(2, 14))

        ctk.CTkButton(
            prof_card,
            text="Crear perfil y ver recomendaciones",
            height=42,
            corner_radius=8,
            fg_color=ACCENT_PRIMARY,
            hover_color=ACCENT_PRIMARY_HOVER,
            text_color=ACCENT_PRIMARY_TEXT,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._handle_add_profile,
        ).pack(anchor="w", padx=18, pady=(0, 18))

    def _refresh_favorite_checkboxes(self) -> None:
        for w in self.favs_frame.winfo_children():
            w.destroy()
        self.fav_checkbox_vars.clear()

        for song in self.catalog:
            var = ctk.BooleanVar(value=False)
            self.fav_checkbox_vars[song["id"]] = var
            ctk.CTkCheckBox(
                self.favs_frame,
                text=f"{song['titulo']}  ({', '.join(song['generos'])})",
                variable=var,
                text_color=TEXT_PRIMARY,
                fg_color=ACCENT_PRIMARY,
                hover_color=ACCENT_PRIMARY_HOVER,
                border_color=BORDER_INPUT,
                checkmark_color=ACCENT_PRIMARY_TEXT,
                font=ctk.CTkFont(size=12),
            ).pack(anchor="w", padx=10, pady=4)

    def _handle_add_song(self) -> None:
        title_ok = self.song_title_field.validate(force=True)
        genres_ok = self.song_genres_field.validate(force=True)
        if not title_ok:
            self.song_title_field.focus()
            self._show_status("Revisa los campos obligatorios del formulario de canción.", kind="error")
            return
        if not genres_ok:
            self.song_genres_field.focus()
            self._show_status("Ingresa al menos un género musical válido.", kind="error")
            return

        title = self.song_title_field.get()
        genres = [g.strip() for g in self.song_genres_field.get().split(",") if g.strip()]
        try:
            song_id = self.engine.add_song(title, genres, persist=self.persist_song_var.get())
        except Exception as err:
            self._show_status(str(err), kind="error")
            self.song_title_field.focus()
            return

        self.song_title_field.reset()
        self.song_genres_field.reset()
        self.catalog = self.engine.get_catalog()
        self._refresh_catalog_list()
        self._refresh_favorite_checkboxes()
        if self.selected_profile_id:
            self._render_profile_view(self.selected_profile_id)
        self._show_status(f"Canción '{title}' (ID: {song_id}) registrada en Prolog.", kind="success")

    def _handle_add_profile(self) -> None:
        if not self.prof_name_field.validate(force=True):
            self.prof_name_field.focus()
            self._show_status("Escribe un nombre válido para el nuevo perfil.", kind="error")
            return

        name = self.prof_name_field.get()
        favs = [cid for cid, var in self.fav_checkbox_vars.items() if var.get()]
        prefs = [g.strip() for g in self.prof_pref_field.get().split(",") if g.strip()]
        rejs = [g.strip() for g in self.prof_rej_field.get().split(",") if g.strip()]

        try:
            pid = self.engine.add_profile(
                name, favs, prefs, rejs, persist=self.persist_prof_var.get()
            )
        except Exception as err:
            self._show_status(str(err), kind="error")
            self.prof_name_field.focus()
            return

        self.prof_name_field.reset()
        self.prof_pref_field.reset()
        self.prof_rej_field.reset()
        for var in self.fav_checkbox_vars.values():
            var.set(False)

        self.profiles = self.engine.get_profiles()
        self._render_profile_buttons()
        self.select_profile(pid)
        self._show_status(f"Perfil '{name}' (ID: {pid}) creado y seleccionado.", kind="success")

    def _build_console_tab(self) -> None:
        header = ctk.CTkFrame(
            self.tab_console,
            fg_color=BG_CARD,
            border_width=1,
            border_color=BORDER_SUBTLE,
            corner_radius=12,
        )
        header.pack(fill="x", padx=6, pady=(6, 10))

        ctk.CTkLabel(
            header,
            text="Consulta directa a Prolog",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w", padx=16, pady=(12, 2))

        ctk.CTkLabel(
            header,
            text="Ejecuta predicados sobre sponify_2.pl (ej. recomendar(salvador, Titulos) o generos_de_interes(mariana, G)).",
            text_color=TEXT_SECONDARY,
            font=ctk.CTkFont(size=11),
            wraplength=700,
            justify="left",
        ).pack(anchor="w", padx=16, pady=(0, 8))

        input_row = ctk.CTkFrame(header, fg_color="transparent")
        input_row.pack(fill="x", padx=16, pady=(0, 8))

        self.query_entry = ctk.CTkEntry(
            input_row,
            placeholder_text="Escribe una consulta Prolog y presiona Enter...",
            placeholder_text_color=TEXT_PLACEHOLDER,
            height=40,
            corner_radius=8,
            fg_color=BG_INPUT,
            border_color=BORDER_INPUT,
            border_width=2,
            text_color=TEXT_PRIMARY,
            font=ctk.CTkFont(family="Consolas", size=13),
        )
        self.query_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self._style_focus_entry(self.query_entry)
        self.query_entry.bind("<Return>", lambda _: self._run_console_query())

        ctk.CTkButton(
            input_row,
            text="Consultar",
            width=110,
            height=40,
            corner_radius=8,
            fg_color=ACCENT_PRIMARY,
            hover_color=ACCENT_PRIMARY_HOVER,
            text_color=ACCENT_PRIMARY_TEXT,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._run_console_query,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            input_row,
            text="Limpiar",
            width=82,
            height=40,
            corner_radius=8,
            fg_color=BG_SIDEBAR,
            hover_color=BG_CARD_HOVER,
            border_width=1,
            border_color=BORDER_INPUT,
            text_color=TEXT_PRIMARY,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._clear_console,
        ).pack(side="right")

        quick_row = ctk.CTkFrame(header, fg_color="transparent")
        quick_row.pack(fill="x", padx=16, pady=(0, 12))
        for q in [
            "recomendar(salvador)",
            "recomendar(salvador, T)",
            "generos_de_interes(salvador, G)",
            "recomendar(martin)",
        ]:
            ctk.CTkButton(
                quick_row,
                text=q,
                height=32,
                corner_radius=6,
                fg_color=ACCENT_SOFT_BG,
                hover_color=BG_CARD_HOVER,
                border_width=1,
                border_color=BORDER_SUBTLE,
                text_color=ACCENT_SOFT_TEXT,
                font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
                command=lambda expr=q: self._set_and_run_query(expr),
            ).pack(side="left", padx=(0, 6))

        self.console_out = ctk.CTkTextbox(
            self.tab_console,
            fg_color=BG_CARD,
            border_color=BORDER_INPUT,
            border_width=1,
            corner_radius=10,
            font=ctk.CTkFont(family="Consolas", size=13),
            text_color=TEXT_PRIMARY,
            scrollbar_button_color=SCROLLBAR_THUMB,
            scrollbar_button_hover_color=SCROLLBAR_HOVER,
        )
        self.console_out.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self.console_out.insert("1.0", "% Listo para consultar sponify_2.pl\n")

    def _clear_console(self) -> None:
        self.console_out.delete("1.0", "end")
        self.console_out.insert("1.0", "% Consola limpia. Listo para consultar sponify_2.pl\n")

    def _set_and_run_query(self, expr: str) -> None:
        self.query_entry.delete(0, "end")
        self.query_entry.insert(0, expr)
        self._run_console_query()

    def _run_console_query(self) -> None:
        expr = self.query_entry.get().strip()
        result = self.engine.raw_query(expr)
        self.console_out.insert("end", f"\n?- {expr}.\n{result}\n")
        self.console_out.see("end")

    def _refresh_catalog_list(self) -> None:
        for w in self.cat_scroll.winfo_children():
            w.destroy()
        term = _strip_accents(self.search_var.get().strip().lower())
        filtered = [
            s
            for s in self.catalog
            if not term
            or term in _strip_accents(s["titulo"].lower())
            or term in _strip_accents(s["id"].lower())
            or any(term in _strip_accents(g.lower()) for g in s["generos"])
        ]
        self.catalog_count_label.configure(
            text=f"Mostrando {len(filtered)} de {len(self.catalog)} canciones"
        )

        if not filtered:
            empty = ctk.CTkFrame(
                self.cat_scroll,
                fg_color=BG_CARD,
                border_width=1,
                border_color=BORDER_SUBTLE,
                corner_radius=10,
            )
            empty.pack(fill="x", pady=6, padx=4)
            ctk.CTkLabel(
                empty,
                text="⚠  No se encontraron canciones que coincidan con tu búsqueda.",
                font=ctk.CTkFont(size=13, weight="bold"),
                text_color=TEXT_WARN,
            ).pack(anchor="w", padx=16, pady=14)
            return

        for song in filtered:
            card = ctk.CTkFrame(
                self.cat_scroll,
                fg_color=BG_CARD,
                border_width=1,
                border_color=BORDER_SUBTLE,
                corner_radius=10,
            )
            card.pack(fill="x", pady=4, padx=4)

            ctk.CTkLabel(
                card,
                text=song["titulo"],
                font=ctk.CTkFont(size=14, weight="bold"),
                text_color=TEXT_PRIMARY,
            ).pack(anchor="w", padx=16, pady=(10, 2))

            ctk.CTkLabel(
                card,
                text=f"ID: {song['id']}   ·   Géneros: {' · '.join(song['generos'])}",
                font=ctk.CTkFont(size=12),
                text_color=TEXT_SECONDARY,
                wraplength=680,
                justify="left",
            ).pack(anchor="w", padx=16, pady=(0, 10))

    def select_profile(self, person_id: str) -> None:
        self.selected_profile_id = person_id
        names = dict(self.profiles)
        for pid, btn in self.profile_buttons.items():
            nombre = names.get(pid, pid)
            if pid == person_id:
                btn.configure(
                    text=f"●  {nombre}",
                    fg_color=ACCENT_SOFT_BG,
                    text_color=ACCENT_SOFT_TEXT,
                    font=ctk.CTkFont(size=14, weight="bold"),
                )
            else:
                btn.configure(
                    text=f"   {nombre}",
                    fg_color="transparent",
                    text_color=TEXT_PRIMARY,
                    font=ctk.CTkFont(size=14),
                )

        self.tabs.set("Recomendaciones")
        self._render_profile_view(person_id)
        self._update_window_title()

    def _render_profile_view(self, person_id: str) -> None:
        for w in self.rec_scroll.winfo_children():
            w.destroy()

        nombre = dict(self.profiles).get(person_id, person_id)
        data = self.engine.get_profile_details(person_id)

        header = ctk.CTkFrame(
            self.rec_scroll,
            fg_color=BG_CARD,
            border_width=1,
            border_color=BORDER_SUBTLE,
            corner_radius=12,
        )
        header.pack(fill="x", pady=(4, 16), padx=4)

        ctk.CTkLabel(
            header,
            text=f"Mix recomendado para {nombre}",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color=ACCENT_PRIMARY,
        ).pack(anchor="w", padx=18, pady=(16, 8))

        fav_txt = ", ".join(data["favoritas"]) if data["favoritas"] else "Ninguna precargada"
        ctk.CTkLabel(
            header,
            text=f"♥  Favoritas: {fav_txt}",
            font=ctk.CTkFont(size=13),
            text_color=TEXT_PRIMARY,
            wraplength=680,
            justify="left",
        ).pack(anchor="w", padx=18, pady=(0, 5))

        inf_txt = ", ".join(data["generos_interes"]) if data["generos_interes"] else "Ninguno"
        ctk.CTkLabel(
            header,
            text=f"✓  Géneros de interés inferidos: {inf_txt}",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=TEXT_SUCCESS,
            wraplength=680,
            justify="left",
        ).pack(anchor="w", padx=18, pady=(0, 5))

        rej_txt = ", ".join(data["generos_rechazados"]) if data["generos_rechazados"] else "Ninguno"
        ctk.CTkLabel(
            header,
            text=f"✕  Géneros rechazados (excluidos): {rej_txt}",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=TEXT_DANGER,
            wraplength=680,
            justify="left",
        ).pack(anchor="w", padx=18, pady=(0, 16))

        mejores = data["mejores"]
        if not mejores:
            empty_card = ctk.CTkFrame(
                self.rec_scroll,
                fg_color=BG_WARN,
                border_width=1,
                border_color=BORDER_WARN,
                corner_radius=12,
            )
            empty_card.pack(fill="x", padx=4, pady=6)

            ctk.CTkLabel(
                empty_card,
                text="⚠  Sin canciones candidatas con coincidencias",
                font=ctk.CTkFont(size=16, weight="bold"),
                text_color=TEXT_WARN,
            ).pack(anchor="w", padx=18, pady=(14, 4))

            ctk.CTkLabel(
                empty_card,
                text=(
                    f"Ninguna canción disponible en el catálogo coincide con los géneros de interés "
                    f"de {nombre} sin pertenecer a un género rechazado."
                ),
                font=ctk.CTkFont(size=13),
                text_color=TEXT_PRIMARY,
                wraplength=680,
                justify="left",
            ).pack(anchor="w", padx=18, pady=(0, 14))
            return

        empate_txt = " (empate en puntuación máxima)" if len(mejores) > 1 else ""
        pts = data["max_puntos"]
        gen_lbl = "género coincidente" if pts == 1 else "géneros coincidentes"
        ctk.CTkLabel(
            self.rec_scroll,
            text=f"★  Recomendación principal — {pts} {gen_lbl}{empate_txt}",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=ACCENT_PRIMARY,
        ).pack(anchor="w", padx=8, pady=(4, 8))

        for song in mejores:
            self._add_song_card(self.rec_scroll, song, highlight=True)

        otras = data["otras_candidatas"]
        if otras:
            ctk.CTkLabel(
                self.rec_scroll,
                text="Otras canciones candidatas (menor puntuación)",
                font=ctk.CTkFont(size=14, weight="bold"),
                text_color=TEXT_SECONDARY,
            ).pack(anchor="w", padx=8, pady=(18, 8))

            for song in otras:
                self._add_song_card(self.rec_scroll, song, highlight=False)

    def _add_song_card(self, parent, song: dict, highlight: bool) -> None:
        card = ctk.CTkFrame(
            parent,
            fg_color=BG_CARD,
            border_width=2 if highlight else 1,
            border_color=ACCENT_PRIMARY if highlight else BORDER_SUBTLE,
            corner_radius=10,
        )
        card.pack(fill="x", padx=4, pady=5)
        card.grid_columnconfigure(0, weight=1)

        left = ctk.CTkFrame(card, fg_color="transparent")
        left.grid(row=0, column=0, sticky="w", padx=16, pady=12)

        title_prefix = "★  " if highlight else ""
        ctk.CTkLabel(
            left,
            text=f"{title_prefix}{song['titulo']}",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w")

        ctk.CTkLabel(
            left,
            text=" · ".join(song["generos"]),
            font=ctk.CTkFont(size=12),
            text_color=TEXT_SECONDARY,
            wraplength=560,
            justify="left",
        ).pack(anchor="w", pady=(2, 0))

        badge_color = ACCENT_PRIMARY if highlight else ACCENT_SOFT_BG
        badge_text_color = ACCENT_PRIMARY_TEXT if highlight else ACCENT_SOFT_TEXT
        pts_label = "1 pt" if song["puntos"] == 1 else f"{song['puntos']} pts"
        ctk.CTkLabel(
            card,
            text=pts_label,
            fg_color=badge_color,
            text_color=badge_text_color,
            corner_radius=12,
            font=ctk.CTkFont(size=12, weight="bold"),
            padx=12,
            pady=4,
        ).grid(row=0, column=1, sticky="e", padx=16)

    def _reload_prolog(self) -> None:
        try:
            self.engine.reload()
            self.profiles = self.engine.get_profiles()
            self.catalog = self.engine.get_catalog()
            self._render_profile_buttons()
            self._refresh_catalog_list()
            self._refresh_favorite_checkboxes()
            if self.selected_profile_id:
                self.select_profile(self.selected_profile_id)
            self._show_status("Base de conocimiento recargada correctamente.", kind="success")
        except Exception as err:
            self._show_status(f"Error al recargar: {err}", kind="error")


if __name__ == "__main__":
    app = SponifyApp()
    app.mainloop()
