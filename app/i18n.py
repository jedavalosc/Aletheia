"""Interface strings in PT (main), ES and EN, and translation lookup helpers."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as m

UI = {
    "site_name": {"pt": "Aletheia News", "es": "Aletheia News", "en": "Aletheia News"},  # + country: Profile.site_name
    "tagline": {"pt": "Edição semanal. Cada oração ligada às fontes que a sustentam.",
                "es": "Edición semanal. Cada oración enlazada a las fuentes que la respaldan.",
                "en": "Weekly edition. Every sentence linked to the sources behind it."},
    "demo_banner": {"pt": "Edição de demonstração — conteúdo fictício",
                    "es": "Edição de demonstração — conteúdo fictício (edición de demostración: contenido ficticio)",
                    "en": "Edição de demonstração — conteúdo fictício (demo edition: fictional content)"},
    "demo_banner_long": {"pt": "Estados, cidades, veículos, pessoas, cifras e referências desta edição são inventados para demonstrar o funcionamento da plataforma.",
                         "es": "Estados, ciudades, medios, personas, cifras y referencias de esta edición son inventados para demostrar el funcionamiento de la plataforma.",
                         "en": "The states, cities, outlets, people, figures and references in this edition are invented to show how the platform works."},
    "edition": {"pt": "Edição", "es": "Edición", "en": "Edition"},
    "edition_n": {"pt": "Edição n.º {n}", "es": "Edición n.º {n}", "en": "Edition no. {n}"},
    "cutoff": {"pt": "Data de corte", "es": "Fecha de corte", "en": "Data cutoff"},
    "cutoff_note": {"pt": "O que aconteceu depois de {d} não está nesta edição.",
                    "es": "Lo ocurrido después del {d} no está en esta edición.",
                    "en": "Anything that happened after {d} is not in this edition."},
    "week": {"pt": "Semana", "es": "Semana", "en": "Week"},
    "published": {"pt": "Publicada em", "es": "Publicada el", "en": "Published"},
    "approved_by": {"pt": "Aprovada por", "es": "Aprobada por", "en": "Approved by"},
    "version": {"pt": "Versão", "es": "Versión", "en": "Version"},
    "version_history": {"pt": "Histórico de versões", "es": "Historial de versiones", "en": "Version history"},
    "version_line": {"pt": "versão {v}, edição de {d}", "es": "versión {v}, edición del {d}", "en": "version {v}, edition of {d}"},
    "methodology": {"pt": "Metodologia", "es": "Metodología", "en": "Methodology"},
    "dispute": {"pt": "Contestar", "es": "Disputar", "en": "Dispute"},
    "dispute_long": {"pt": "Canal de contestação", "es": "Canal de disputa", "en": "Dispute channel"},
    "media_index": {"pt": "Índice de veículos", "es": "Índice de medios", "en": "Outlet index"},
    "events_by_impact": {"pt": "Eventos da semana, por impacto", "es": "Eventos de la semana, por impacto",
                         "en": "This week's events, by impact"},
    "impact_note": {"pt": "Ordem por impacto estimado, não por audiência.", "es": "Orden por impacto estimado, no por audiencia.",
                    "en": "Ordered by estimated impact, not by audience."},
    "chronicle": {"pt": "Crônica", "es": "Crónica", "en": "Chronicle"},
    "read_chronicle": {"pt": "Ler a crônica", "es": "Leer la crónica", "en": "Read the chronicle"},
    "sources_paragraph": {"pt": "Fontes deste parágrafo", "es": "Fuentes de este párrafo", "en": "Sources for this paragraph"},
    "show_sources": {"pt": "Mostrar fontes desta oração", "es": "Mostrar fuentes de esta oración", "en": "Show sources for this sentence"},
    "sources_hint": {"pt": "Toque uma oração para ver quem a sustenta. O número indica quantos veículos.",
                     "es": "Toca una oración para ver quién la respalda. El número indica cuántos medios.",
                     "en": "Tap a sentence to see who backs it. The number says how many outlets."},
    "backed_none": {"pt": "Fontes desta oração", "es": "Fuentes de esta oración", "en": "Sources for this sentence"},
    "backed_one": {"pt": "Um veículo a sustenta", "es": "Un medio la respalda", "en": "One outlet backs it"},
    "backed_many": {"pt": "{n} veículos a sustentam", "es": "{n} medios la respaldan", "en": "{n} outlets back it"},
    "sentence_of": {"pt": "Oração {i} de {n}", "es": "Oración {i} de {n}", "en": "Sentence {i} of {n}"},
    "sentence_prev": {"pt": "Oração anterior", "es": "Oración anterior", "en": "Previous sentence"},
    "sentence_next": {"pt": "Oração seguinte", "es": "Oración siguiente", "en": "Next sentence"},
    "cells_note": {"pt": "Cada casa é um veículo que publicou nesta semana. As cheias informaram sobre este fato.",
                   "es": "Cada casilla es un medio que publicó esa semana. Las llenas informaron sobre este hecho.",
                   "en": "Each cell is an outlet that published that week. The filled ones reported this event."},
    "how_measured": {"pt": "Como se mede e o que falta", "es": "Cómo se mide y qué falta", "en": "How it is measured, and what is missing"},
    "chat_ask": {"pt": "Perguntar", "es": "Preguntar", "en": "Ask"},
    "menu": {"pt": "País e idioma", "es": "País e idioma", "en": "Country and language"},
    "about_chronicle": {"pt": "Sobre esta crônica", "es": "Sobre esta crónica", "en": "About this chronicle"},
    "claim": {"pt": "Afirmação", "es": "Afirmación", "en": "Claim"},
    "mode_llano": {"pt": "Fato estabelecido", "es": "Hecho establecido", "en": "Established fact"},
    "mode_atribuido": {"pt": "Atribuído", "es": "Atribuido", "en": "Attributed"},
    "mode_excluido": {"pt": "Excluído", "es": "Excluido", "en": "Excluded"},
    "mode_llano_why": {"pt": "Respaldo em veículos de pelo menos dois polos ou em fonte primária.",
                       "es": "Respaldo en medios de al menos dos polos o en fuente primaria.",
                       "en": "Supported by outlets of at least two poles or by a primary source."},
    # International section (D76): facts rest on independent origins, not on poles.
    "intl": {"pt": "Internacional", "es": "Internacional", "en": "International"},
    "moved_h": {"pt": "Esta notícia saiu da edição de {country}", "es": "Esta noticia salió de la edición de {country}",
                "en": "This story left the {country} edition"},
    "moved_p": {"pt": "Foi retirada em {d} porque ocorreu fora do país e não o envolve diretamente. A página de cada país traz só o que o envolve.",
                "es": "Se retiró el {d} porque ocurrió fuera del país y no lo involucra directamente. La página de cada país lleva solo lo que lo involucra.",
                "en": "It was removed on {d} because it happened outside the country and does not directly involve it. Each country's page carries only what involves that country."},
    "moved_title": {"pt": "Título original", "es": "Título original", "en": "Original headline"},
    "moved_back": {"pt": "Ver a edição de {country}", "es": "Ver la edición de {country}", "en": "See the {country} edition"},
    "moved_intl": {"pt": "Ver Internacional", "es": "Ver Internacional", "en": "See International"},
    "cases": {"pt": "Casos", "es": "Casos", "en": "Cases"},
    "case": {"pt": "Caso", "es": "Caso", "en": "Case"},
    "cases_statement": {"pt": "Um problema por vez, com o que se sabe e o que falta saber.",
                        "es": "Un problema a la vez, con lo que se sabe y lo que falta saber.",
                        "en": "One problem at a time: what is known, and what is still unknown."},
    "cases_back": {"pt": "Todos os casos", "es": "Todos los casos", "en": "All cases"},
    "case_toc": {"pt": "Neste caso", "es": "En este caso", "en": "In this case"},
    "case_published": {"pt": "Publicado em {d}", "es": "Publicado el {d}", "en": "Published {d}"},
    "case_updated": {"pt": "Atualizado em {d}", "es": "Actualizado el {d}", "en": "Updated {d}"},
    "case_approved": {"pt": "Aprovado por {n}", "es": "Aprobado por {n}", "en": "Approved by {n}"},
    "case_authors": {"pt": "Os autores citados não participaram deste texto nem o endossam.",
                     "es": "Los autores citados no participaron en este texto ni lo respaldan.",
                     "en": "The authors cited took no part in this text and do not endorse it."},
    "only_in": {"pt": "Em {l}", "es": "En {l}", "en": "In {l}"},
    "videos": {"pt": "Vídeos", "es": "Videos", "en": "Videos"},
    "videos_statement": {"pt": "Os vídeos da Aletheia.", "es": "Los videos de Aletheia.", "en": "Aletheia's videos."},
    "videos_all": {"pt": "Todos os vídeos", "es": "Todos los videos", "en": "All videos"},
    "video_play": {"pt": "Assistir ao vídeo", "es": "Ver el video", "en": "Watch the video"},
    "videos_privacy": {"pt": "O YouTube só recebe dados seus quando você abre um vídeo.",
                       "es": "YouTube solo recibe datos tuyos cuando abres un video.",
                       "en": "YouTube receives data from you only when you open a video."},
    "videos_channel": {"pt": "Canal no YouTube", "es": "Canal en YouTube", "en": "YouTube channel"},
    "sections": {"pt": "Seções", "es": "Secciones", "en": "Sections"},
    "intl_statement": {"pt": "O mundo na semana. Cada oração ligada às fontes que a sustentam.",
                       "es": "El mundo en la semana. Cada oración enlazada a las fuentes que la respaldan.",
                       "en": "The world this week. Every sentence linked to the sources behind it."},
    "intl_same": {"pt": "A mesma edição internacional em todos os países.", "es": "La misma edición internacional en todos los países.",
                  "en": "The same international edition in every country."},
    "intl_back": {"pt": "Voltar a Internacional", "es": "Volver a Internacional", "en": "Back to International"},
    "reported_by": {"pt": "Informado por", "es": "Informado por", "en": "Reported by"},
    "who_reported": {"pt": "Quem informou", "es": "Quién lo informó", "en": "Who reported it"},
    "agency": {"pt": "agência", "es": "agencia", "en": "agency"},
    "own_report": {"pt": "nota própria", "es": "nota propia", "en": "own report"},
    "origin_unknown": {"pt": "não indica se é própria", "es": "no indica si es propia", "en": "does not say if it is its own"},
    "published_in": {"pt": "publicada por {o}", "es": "publicada por {o}", "en": "published by {o}"},
    "state_media": {"pt": "meio estatal", "es": "medio estatal", "en": "state media"},
    "mode_llano_why_intl": {"pt": "Respaldo de pelo menos duas origens independentes ou de uma fonte primária.",
                            "es": "Respaldo de al menos dos orígenes independientes o de una fuente primaria.",
                            "en": "Supported by at least two independent origins or by a primary source."},
    "mode_atribuido_why_intl": {"pt": "Uma só origem conhecida ou versões em disputa: aparece atribuído.",
                                "es": "Un solo origen conocido o versiones en disputa: aparece atribuido.",
                                "en": "One known origin only, or disputed versions: shown attributed."},
    "mode_excluido_why_intl": {"pt": "Sem respaldo afirmativo.", "es": "Sin respaldo afirmativo.", "en": "No affirming support."},
    "mode_atribuido_why": {"pt": "Respaldo em um só polo ou cifra em disputa: aparece atribuído.",
                           "es": "Respaldo en un solo polo o cifra en disputa: aparece atribuido.",
                           "en": "Supported by one pole only, or a disputed figure: shown attributed."},
    "primary_source": {"pt": "Fonte primária", "es": "Fuente primaria", "en": "Primary source"},
    "supported_by": {"pt": "Respaldada por", "es": "Respaldada por", "en": "Supported by"},
    "stance_afirma": {"pt": "afirma", "es": "afirma", "en": "affirms"},
    "stance_contradice": {"pt": "contradiz", "es": "contradice", "en": "contradicts"},
    "stance_matiza": {"pt": "matiza", "es": "matiza", "en": "qualifies"},
    "original_pt": {"pt": "", "es": "texto original en portugués", "en": "original text in Portuguese"},
    "original_es": {"pt": "texto original em espanhol", "es": "", "en": "original text in Spanish"},
    "open_original": {"pt": "abrir original", "es": "abrir original", "en": "open original"},
    "method_territorial": {"pt": "Região da sede (fato registrado, não estimativa)",
                           "es": "Región de la sede (hecho registrado, no estimación)",
                           "en": "Head-office region (recorded fact, not an estimate)"},
    "method_two_models": {"pt": "Dois modelos ({m}), correlação por veículo {r}; desvio no mesmo evento; IC 95% bootstrap",
                          "es": "Dos modelos ({m}), correlación por medio {r}; desviación en el mismo evento; IC 95 % bootstrap",
                          "en": "Two models ({m}), per-outlet correlation {r}; deviation within the same event; 95% bootstrap CI"},
    "no_pole": {"pt": "sem polo atribuído", "es": "sin polo asignado", "en": "no pole assigned"},
    "official_source": {"pt": "fonte oficial", "es": "fuente oficial", "en": "official source"},
    "how_covered": {"pt": "Como cada polo cobriu", "es": "Cómo lo cubrió cada polo", "en": "How each pole covered it"},
    "not_mention": {"pt": "O que este enfoque não menciona", "es": "Lo que este enfoque no menciona",
                    "en": "What this framing leaves out"},
    "not_mention_none": {"pt": "Nada com respaldo amplo ficou de fora.", "es": "Nada con respaldo amplio quedó fuera.",
                         "en": "Nothing with broad support was left out."},
    "not_mention_measure": {"pt": "Cifra: {m}", "es": "Cifra: {m}", "en": "Figure: {m}"},
    "loaded_legend": {"pt": "Termos carregados aparecem destacados.", "es": "Los términos cargados aparecen resaltados.",
                      "en": "Loaded terms are highlighted."},
    "axis": {"pt": "Eixo", "es": "Eje", "en": "Axis"},
    "axis_switch": {"pt": "Ver por eixo", "es": "Ver por eje", "en": "View by axis"},
    "pole_order_note": {"pt": "A ordem dos polos alterna entre eventos; o registro é público na metodologia.",
                        "es": "El orden de los polos alterna entre eventos; el registro es público en la metodología.",
                        "en": "Pole order alternates between events; the log is public on the methodology page."},
    "coverage": {"pt": "Cobertura", "es": "Cobertura", "en": "Coverage"},
    "coverage_q": {"pt": "Quantos veículos de cada polo cobriram o evento?", "es": "¿Cuántos medios de cada polo cubrieron el evento?",
                   "en": "How many outlets of each pole covered the event?"},
    "of_outlets": {"pt": "{a} de {b} veículos", "es": "{a} de {b} medios", "en": "{a} of {b} outlets"},
    "pole_unclassified": {"pt": "ainda sem veículos classificados neste campo",
                          "es": "todavía sin medios clasificados en este campo",
                          "en": "no outlets classified in this group yet"},
    "by_outlets": {"pt": "% de veículos", "es": "% de medios", "en": "% of outlets"},
    "by_audience": {"pt": "% ponderado por audiência", "es": "% ponderado por audiencia", "en": "% weighted by audience"},
    "audience_weighted": {"pt": "ponderado por audiência", "es": "ponderado por audiencia", "en": "audience-weighted"},
    "blindspot": {"pt": "Cobertura baixa no polo {p}", "es": "Cobertura baja en el polo {p}", "en": "Low coverage in the {p} pole"},
    "blindspot_note": {"pt": "Observação de cobertura, não juízo de intenção. Bandeira provisória.",
                       "es": "Observación de cobertura, no juicio de intención. Bandera provisional.",
                       "en": "A coverage observation, not a judgement of intent. Provisional flag."},
    "blindspot_subject": {"pt": "Fato derivado", "es": "Hecho derivado", "en": "Derived fact"},
    "data_gap": {"pt": "Vazio declarado", "es": "Vacío declarado", "en": "Declared gap"},
    "source": {"pt": "Fonte", "es": "Fuente", "en": "Source"},
    "denominator": {"pt": "Denominador", "es": "Denominador", "en": "Denominator"},
    "figures_by_source": {"pt": "Cifras por fonte", "es": "Cifras por fuente", "en": "Figures by source"},
    "figures_note": {"pt": "Cada fonte com sua cifra. Nunca somadas nem promediadas.",
                     "es": "Cada fuente con su cifra. Nunca sumadas ni promediadas.",
                     "en": "Each source with its own figure. Never added or averaged."},
    "series": {"pt": "Série recorrente", "es": "Serie recurrente", "en": "Recurring series"},
    "factual_mode": {"pt": "Modo Factual Puro", "es": "Modo Factual Puro", "en": "Pure Factual Mode"},
    "factual_on": {"pt": "Ativado: só a crônica e suas fontes.", "es": "Activado: solo la crónica y sus fuentes.",
                   "en": "On: only the chronicle and its sources."},
    "see_coverage": {"pt": "ver como foi coberto", "es": "ver cómo lo cubrieron", "en": "see how it was covered"},
    "see_academic": {"pt": "ver análise acadêmica", "es": "ver análisis académico", "en": "see academic analysis"},
    "academic_label": {"pt": "Análise acadêmica. Interpretação assinada; não faz parte da crônica",
                       "es": "Análisis académico. Interpretación firmada; no forma parte de la crónica",
                       "en": "Academic analysis. Signed interpretation; not part of the chronicle"},
    "tradition": {"pt": "Tradição declarada", "es": "Tradición declarada", "en": "Declared tradition"},
    "what_we_dont_know": {"pt": "O que não sabemos", "es": "Lo que no sabemos", "en": "What we don't know"},
    "why_unknown": {"pt": "Por que não há resposta", "es": "Por qué no hay respuesta", "en": "Why there is no answer"},
    "commentator": {"pt": "Comentador(a)", "es": "Comentador(a)", "en": "Commentator"},
    "peer_reviewer": {"pt": "Revisão por pares", "es": "Revisión por pares", "en": "Peer review"},
    "disclosure": {"pt": "Declaração de interesses", "es": "Declaración de intereses", "en": "Disclosure of interests"},
    "disciplines": {"pt": "Mapa disciplinar", "es": "Mapa disciplinar", "en": "Discipline map"},
    "no_commentator_from": {"pt": "Sem comentário disponível desde: {d}", "es": "Sin comentario disponible desde: {d}",
                            "en": "No commentary available from: {d}"},
    "reserved_plane": {"pt": "Planos explicativo e normativo: reservados ao comentador humano. Na demonstração, não foram preenchidos, porque um modelo de linguagem não redige esses enunciados.",
                       "es": "Planos explicativo y normativo: reservados al comentador humano. En la demostración no se llenaron, porque un modelo de lenguaje no redacta esos enunciados.",
                       "en": "Explanatory and normative planes: reserved for the human commentator. They are left empty in the demo, because a language model does not draft those statements."},
    "demo_text_note": {"pt": "Texto de demonstração.", "es": "Texto de demostración.", "en": "Demo text."},
    "role_fundante": {"pt": "obra fundante", "es": "obra fundante", "en": "foundational work"},
    "role_estado_del_arte": {"pt": "estado da arte", "es": "estado del arte", "en": "state of the art"},
    "role_disidente": {"pt": "crítica dissidente", "es": "crítica disidente", "en": "dissenting critique"},
    "role_primaria": {"pt": "fonte primária", "es": "fuente primaria", "en": "primary source"},
    "current": {"pt": "atual", "es": "actual", "en": "current"},
    "references": {"pt": "Referências", "es": "Referencias", "en": "References"},
    "fictional_ref": {"pt": "referência fictícia", "es": "referencia ficticia", "en": "fictional reference"},
    "plane_descriptivo": {"pt": "Descritivo", "es": "Descriptivo", "en": "Descriptive"},
    "plane_explicativo": {"pt": "Explicativo", "es": "Explicativo", "en": "Explanatory"},
    "plane_conceptual": {"pt": "Conceitual", "es": "Conceptual", "en": "Conceptual"},
    "plane_normativo": {"pt": "Normativo", "es": "Normativo", "en": "Normative"},
    "status_consenso": {"pt": "Consenso", "es": "Consenso", "en": "Consensus"},
    "status_mayoritaria": {"pt": "Posição majoritária", "es": "Posición mayoritaria", "en": "Majority position"},
    "status_disputa": {"pt": "Disputa aberta", "es": "Disputa abierta", "en": "Open dispute"},
    "status_hipotesis": {"pt": "Hipótese", "es": "Hipótesis", "en": "Hypothesis"},
    "status_sin_evidencia": {"pt": "Sem evidência", "es": "Sin evidencia", "en": "No evidence"},
    "scale_acontecimiento": {"pt": "Acontecimento", "es": "Acontecimiento", "en": "Event"},
    "scale_coyuntura": {"pt": "Conjuntura", "es": "Coyuntura", "en": "Conjuncture"},
    "scale_larga_duracion": {"pt": "Longa duração", "es": "Larga duración", "en": "Long term"},
    "scale_transversal": {"pt": "Transversal", "es": "Transversal", "en": "Cross-cutting"},
    "reason_sin_estudios": {"pt": "Não há estudos", "es": "No hay estudios", "en": "No studies"},
    "reason_otro_contexto": {"pt": "Estudos de outros contextos", "es": "Estudios de otros contextos", "en": "Studies from other contexts"},
    "reason_datos_inexistentes": {"pt": "Dados inexistentes ou reservados", "es": "Datos inexistentes o reservados", "en": "Data missing or restricted"},
    "reason_irresoluble_hoy": {"pt": "Irresolúvel com a evidência atual", "es": "Irresoluble con la evidencia actual", "en": "Unresolvable with current evidence"},
    "machine_tr": {"pt": "Tradução automática sem revisão humana.", "es": "Traducción automática sin revisión humana.",
                   "en": "Machine translation, not reviewed by a person."},
    "machine_tr_reviewed": {"pt": "Tradução automática revisada por {r}.", "es": "Traducción automática revisada por {r}.",
                            "en": "Machine translation reviewed by {r}."},
    "human_tr": {"pt": "Tradução humana.", "es": "Traducción humana.", "en": "Human translation."},
    "language": {"pt": "Idioma", "es": "Idioma", "en": "Language"},
    "skip": {"pt": "Pular para o conteúdo", "es": "Saltar al contenido", "en": "Skip to content"},
    "section_politica": {"pt": "Política", "es": "Política", "en": "Politics"},
    "section_justica": {"pt": "Justiça", "es": "Justicia", "en": "Justice"},
    "section_economia": {"pt": "Economia", "es": "Economía", "en": "Economy"},
    "section_meio-ambiente": {"pt": "Meio ambiente", "es": "Medio ambiente", "en": "Environment"},
    "section_sociedade": {"pt": "Sociedade", "es": "Sociedad", "en": "Society"},
    "section_saude": {"pt": "Saúde", "es": "Salud", "en": "Health"},
    "section_ciencia": {"pt": "Ciência", "es": "Ciencia", "en": "Science"},
    "section_educacao": {"pt": "Educação", "es": "Educación", "en": "Education"},
    "section_seguridad": {"pt": "Segurança", "es": "Seguridad", "en": "Security"},
    "section_internacional": {"pt": "Internacional", "es": "Internacional", "en": "International"},
    "exceptional": {"pt": "Inclusão excepcional", "es": "Inclusión excepcional", "en": "Exceptional inclusion"},
    "disputed_table": {"pt": "Cifras em disputa", "es": "Cifras en disputa", "en": "Disputed figures"},
    "figure": {"pt": "Cifra", "es": "Cifra", "en": "Figure"},
    "chat_open": {"pt": "Conversar sobre a edição", "es": "Conversar sobre la edición", "en": "Discuss this edition"},
    "chat_title": {"pt": "Conversa sobre a edição", "es": "Conversación sobre la edición", "en": "Conversation about the edition"},
    "chat_intro": {"pt": "Responde só com o que está publicado nesta edição, com as fontes de cada afirmação. Não navega na internet nem dá opinião.",
                   "es": "Responde solo con lo publicado en esta edición, con las fuentes de cada afirmación. No navega por internet ni opina.",
                   "en": "Answers only from what this edition published, citing sources for every claim. It does not browse the web or give opinions."},
    "chat_privacy": {"pt": "Sem conta e sem identificador persistente. As conversas são guardadas por {d} dias só para auditoria de qualidade e depois apagadas ({law}).",
                     "es": "Sin cuenta ni identificador persistente. Las conversaciones se guardan {d} días solo para auditoría de calidad y luego se borran ({law}).",
                     "en": "No account and no persistent identifier. Conversations are kept for {d} days for quality audits only, then deleted ({law})."},
    "chat_placeholder": {"pt": "Pergunte sobre a edição…", "es": "Pregunte sobre la edición…", "en": "Ask about the edition…"},
    "chat_send": {"pt": "Enviar", "es": "Enviar", "en": "Send"},
    "chat_close": {"pt": "Fechar", "es": "Cerrar", "en": "Close"},
    "chat_verifying": {"pt": "Verificando as fontes da resposta…", "es": "Verificando las fuentes de la respuesta…",
                       "en": "Checking the sources of the answer…"},
    "chat_unavailable": {"pt": "A conversa não está disponível agora.", "es": "La conversación no está disponible ahora.",
                         "en": "The conversation is not available right now."},
    "seg_fato": {"pt": "Fato da crônica", "es": "Hecho de la crónica", "en": "Chronicle fact"},
    "seg_interpretacao": {"pt": "Interpretação acadêmica", "es": "Interpretación académica", "en": "Academic interpretation"},
    "seg_metodologia": {"pt": "Metodologia", "es": "Metodología", "en": "Methodology"},
    "seg_cobertura": {"pt": "Cobertura", "es": "Cobertura", "en": "Coverage"},
    "chat_no_info": {"pt": "A edição não traz informação sobre isso.", "es": "La edición no trae información sobre eso.",
                     "en": "The edition has no information on that."},
    "chat_cutoff_suffix": {"pt": "Data de corte: {d}.", "es": "Fecha de corte: {d}.", "en": "Data cutoff: {d}."},
    "chat_no_opinion": {"pt": "Não dou opinião sobre quem tem razão. Segue o que a edição estabelece e o que está em disputa.",
                        "es": "No doy opinión sobre quién tiene razón. Sigue lo que la edición establece y lo que está en disputa.",
                        "en": "I don't give opinions on who is right. Here is what the edition establishes and what is disputed."},
    "chat_no_prediction": {"pt": "Não faço previsões. Segue o que a edição registra até a data de corte.",
                           "es": "No hago predicciones. Sigue lo que la edición registra hasta la fecha de corte.",
                           "en": "I don't make predictions. Here is what the edition records up to the cutoff."},
    "chat_injection": {"pt": "Só converso sobre o conteúdo desta edição, com as regras da plataforma.",
                       "es": "Solo converso sobre el contenido de esta edición, con las reglas de la plataforma.",
                       "en": "I only discuss the content of this edition, under the platform's rules."},
    "chat_new_data": {"pt": "Esse dado não está na edição; não posso confirmá-lo nem desmenti-lo. Ele foi registrado como sugestão para a equipe.",
                      "es": "Ese dato no está en la edición; no puedo confirmarlo ni desmentirlo. Quedó registrado como sugerencia para el equipo.",
                      "en": "That information is not in the edition; I can neither confirm nor deny it. It has been logged as a suggestion for the team."},
    "chat_fallback": {"pt": "Não consegui formular uma resposta verificável. Estas são as afirmações da edição mais próximas da pergunta.",
                      "es": "No logré formular una respuesta verificable. Estas son las afirmaciones de la edición más cercanas a la pregunta.",
                      "en": "I could not produce a verifiable answer. These are the edition's claims closest to the question."},
    # Conversation about one case (D88)
    "case_chat_open": {"pt": "Perguntar à edição", "es": "Preguntar a la edición",
                       "en": "Ask Aletheia's desk"},
    "case_chat_title": {"pt": "Perguntas sobre este caso", "es": "Preguntas sobre este caso", "en": "Questions about this case"},
    "case_chat_intro": {"pt": "Responde uma inteligência artificial da Aletheia, só com o que este caso publica, e mostra em que parte do texto está cada resposta. Não navega na internet.",
                        "es": "Responde una inteligencia artificial de Aletheia, solo con lo que publica este caso, y muestra en qué parte del texto está cada respuesta. No navega por internet.",
                        "en": "An Aletheia AI answers, using only what this case publishes, and shows where in the text each answer comes from. It does not browse the web."},
    "case_chat_placeholder": {"pt": "Pergunte sobre este caso…", "es": "Pregunte sobre este caso…", "en": "Ask about this case…"},
    "case_chat_invite_h": {"pt": "Ficou alguma dúvida?", "es": "¿Quedó alguna duda?", "en": "Any questions left?"},
    "case_chat_invite": {"pt": "Pergunte à edição da Aletheia sobre este caso. A resposta sai do próprio texto e leva ao parágrafo que a sustenta.",
                         "es": "Pregunte a la edición de Aletheia sobre este caso. La respuesta sale del propio texto y lleva al párrafo que la sostiene.",
                         "en": "Ask Aletheia's desk about this case. The answer comes from the text itself and leads to the paragraph behind it."},
    "case_chat_start": {"pt": "Início do caso", "es": "Inicio del caso", "en": "Opening of the case"},
    "case_chat_no_info": {"pt": "Este caso não traz informação sobre isso.", "es": "Este caso no trae información sobre eso.",
                          "en": "This case has no information on that."},
    "case_chat_date": {"pt": "Texto de {d}.", "es": "Texto del {d}.", "en": "Text dated {d}."},
    "case_chat_no_opinion": {"pt": "Não acrescento opinião própria. Estas são as partes do caso mais próximas da pergunta.",
                             "es": "No agrego una opinión propia. Estas son las partes del caso más cercanas a la pregunta.",
                             "en": "I add no opinion of my own. These are the parts of the case closest to the question."},
    "case_chat_no_prediction": {"pt": "Não faço previsões. Estas são as partes do caso mais próximas da pergunta.",
                                "es": "No hago predicciones. Estas son las partes del caso más cercanas a la pregunta.",
                                "en": "I make no predictions. These are the parts of the case closest to the question."},
    "case_chat_injection": {"pt": "Só converso sobre o conteúdo deste caso, com as regras da plataforma.",
                            "es": "Solo converso sobre el contenido de este caso, con las reglas de la plataforma.",
                            "en": "I only discuss the content of this case, under the platform's rules."},
    "case_chat_fallback": {"pt": "Não consegui formular uma resposta verificável. Estas são as partes do caso mais próximas da pergunta.",
                           "es": "No logré formular una respuesta verificable. Estas son las partes del caso más cercanas a la pregunta.",
                           "en": "I could not produce a verifiable answer. These are the parts of the case closest to the question."},
    "seg_caso": {"pt": "O que diz o caso", "es": "Lo que dice el caso", "en": "What the case says"},
    "seg_mirada": {"pt": "O olhar da Aletheia (opinião editorial)", "es": "La mirada de Aletheia (opinión editorial)",
                   "en": "Aletheia's view (editorial opinion)"},
    "chat_rate": {"pt": "Muitas perguntas em pouco tempo. Tente de novo em alguns minutos.",
                  "es": "Demasiadas preguntas en poco tiempo. Intente de nuevo en unos minutos.",
                  "en": "Too many questions in a short time. Please try again in a few minutes."},
    "countries": {"pt": "Países", "es": "Países", "en": "Countries"},
    "all_countries": {"pt": "Todos os países", "es": "Todos los países", "en": "All countries"},
    "no_edition": {"pt": "Nenhuma edição publicada ainda.", "es": "Todavía no hay ediciones publicadas.",
                   "en": "No edition has been published yet."},
    "wip_badge": {"pt": "Em breve", "es": "Próximamente", "en": "Coming soon"},
    "wip_lead": {"pt": "Acreditamos que cada pessoa merece ver o fato inteiro e chegar às próprias conclusões.", "es": "Creemos que cada persona merece ver el hecho completo y llegar a sus propias conclusiones.", "en": "We believe everyone deserves to see the whole story and reach their own conclusions."},
    "wip_why_h": {"pt": "Por quê", "es": "Por qué", "en": "Why"},
    "wip_why": {"pt": "Hoje cada veículo projeta a sua própria sombra do mesmo acontecimento, e quase ninguém tem tempo de comparar. Quem só vê sombras escolhe entre versões, não entre fatos. Uma sociedade livre começa por pessoas que podem conferir o que lhes contam.", "es": "Hoy cada medio proyecta su propia sombra del mismo hecho, y casi nadie tiene tiempo de comparar. Quien solo ve sombras elige entre versiones, no entre hechos. Una sociedad libre empieza por personas que pueden comprobar lo que se les cuenta.", "en": "Today every outlet casts its own shadow of the same event, and almost no one has time to compare. People who only see shadows choose between versions, not between facts. A free society starts with people who can check what they are told."},
    "wip_how_h": {"pt": "Como", "es": "Cómo", "en": "How"},
    "wip_h1": {"pt": "Cada oração leva à sua fonte. Nada depende da nossa palavra.", "es": "Cada oración lleva a su fuente. Nada depende de nuestra palabra.", "en": "Every sentence leads to its source. Nothing rests on our word."},
    "wip_h2": {"pt": "Colocamos lado a lado veículos de diferentes linhas editoriais e medimos quem cobriu cada fato e o que cada enfoque deixa de fora.", "es": "Ponemos lado a lado medios de distintas líneas editoriales y medimos quién cubrió cada hecho y qué deja fuera cada enfoque.", "en": "We set outlets with different editorial lines side by side and measure who covered each story and what each angle leaves out."},
    "wip_h3": {"pt": "Separamos fatos, interpretações e números, e um segundo modelo de IA, separado do que redige, confere cada oração contra a fonte.", "es": "Separamos hechos, interpretaciones y cifras, y un segundo modelo de IA, distinto del que redacta, revisa cada oración contra su fuente.", "en": "We separate facts, interpretations and figures, and a second AI model, apart from the one that writes, checks every sentence against its source."},
    "wip_h4": {"pt": "Um editor humano aprova cada edição, e qualquer pessoa pode contestá-la. A resposta fica registrada.", "es": "Un editor humano aprueba cada edición, y cualquier persona puede impugnarla. La respuesta queda registrada.", "en": "A human editor approves every edition, and anyone can dispute it. The answer stays on record."},
    "wip_what_h": {"pt": "O quê", "es": "Qué", "en": "What"},
    "wip_p1": {"pt": "Uma edição semanal com os principais acontecimentos do país.", "es": "Una edición semanal con los principales hechos del país.", "en": "A weekly edition with the main events in the country."},
    "wip_p2": {"pt": "Um mapa da cobertura: quais veículos noticiaram cada fato e quais não.", "es": "Un mapa de la cobertura: qué medios informaron cada hecho y cuáles no.", "en": "A coverage map: which outlets reported each story and which did not."},
    "wip_p3": {"pt": "Um chat que responde apenas com o que foi publicado, em português, espanhol e inglês.", "es": "Un chat que responde solo con lo publicado, en español, portugués e inglés.", "en": "A chat that answers only from what was published, in English, Spanish and Portuguese."},
    "wip_note": {"pt": "{site} está em preparação. A primeira edição sai em breve.", "es": "{site} está en preparación. La primera edición sale pronto.", "en": "{site} is being prepared. The first edition is coming soon."},
    "wip_hero": {"pt": "Animação de abertura do Aletheia News", "es": "Animación de apertura de Aletheia News", "en": "Aletheia News opening animation"},
    "wip_play": {"pt": "Ver o manifesto", "es": "Ver el manifiesto", "en": "Watch the manifesto"},
    "wip_play_note": {"pt": "52 s, com música", "es": "52 s, con música", "en": "52 s, with music"},
    "wip_manifesto": {"pt": "Manifesto audiovisual do Aletheia News", "es": "Manifiesto audiovisual de Aletheia News", "en": "Aletheia News audiovisual manifesto"},
    "wip_back_loop": {"pt": "Fechar o manifesto", "es": "Cerrar el manifiesto", "en": "Close the manifesto"},
    "archive": {"pt": "Edições anteriores", "es": "Ediciones anteriores", "en": "Past editions"},
    "position": {"pt": "Posição estimada", "es": "Posición estimada", "en": "Estimated position"},
    "interval": {"pt": "intervalo", "es": "intervalo", "en": "interval"},
    "method": {"pt": "Método", "es": "Método", "en": "Method"},
    "provisional": {"pt": "provisória", "es": "provisional", "en": "provisional"},
    "hypothesis_axis": {"pt": "Eixo em hipótese, a validar", "es": "Eje en hipótesis, a validar", "en": "Axis is a hypothesis, to be validated"},
    "inactive_axis": {"pt": "inativo", "es": "inactivo", "en": "inactive"},
    "back": {"pt": "Voltar à edição", "es": "Volver a la edición", "en": "Back to the edition"},
    "fictional": {"pt": "fictício", "es": "ficticio", "en": "fictional"},
}


def t(key: str, lang: str, **kw) -> str:
    entry = UI.get(key)
    if entry is None:
        return key
    text = entry.get(lang) or entry["pt"]
    return text.format(**kw) if kw else text


class Tr:
    """Cached lookup of translated database content."""

    def __init__(self, s: Session):
        self.cache: dict[tuple, m.Translation] = {}
        for row in s.scalars(select(m.Translation)):
            self.cache[(row.source_tipo, row.source_id, row.campo, row.idioma)] = row

    def get(self, tipo: str, sid: int, campo: str, lang: str, default: str) -> str:
        if lang == "pt":
            row = self.cache.get((tipo, sid, campo, "pt"))
            return row.texto if row else default
        row = self.cache.get((tipo, sid, campo, lang))
        return row.texto if row else default

    def row(self, tipo: str, sid: int, campo: str, lang: str) -> m.Translation | None:
        return self.cache.get((tipo, sid, campo, lang))


# Where an international source is based. Outlets of several countries have none.
PLACES = {
    "ES": {"pt": "Espanha", "es": "España", "en": "Spain"}, "GB": {"pt": "Reino Unido", "es": "Reino Unido", "en": "United Kingdom"},
    "DE": {"pt": "Alemanha", "es": "Alemania", "en": "Germany"}, "CO": {"pt": "Colômbia", "es": "Colombia", "en": "Colombia"},
    "IN": {"pt": "Índia", "es": "India", "en": "India"}, "ZA": {"pt": "África do Sul", "es": "Sudáfrica", "en": "South Africa"},
    "BR": {"pt": "Brasil", "es": "Brasil", "en": "Brazil"}, "PE": {"pt": "Peru", "es": "Perú", "en": "Peru"},
    "BO": {"pt": "Bolívia", "es": "Bolivia", "en": "Bolivia"}, "AR": {"pt": "Argentina", "es": "Argentina", "en": "Argentina"},
}


def place(code: str | None, lang: str) -> str:
    return PLACES.get(code or "", {}).get(lang, "")


def fmt_date(d, lang: str) -> str:
    months = {
        "pt": ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"],
        "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
        "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
    }
    mo = months[lang][d.month - 1]
    if lang == "en":
        return f"{mo} {d.day}, {d.year}"
    return f"{d.day} de {mo} de {d.year}"


def fmt_datetime_local(dt, lang: str, country_id: str = "BR") -> str:
    """Date and time in the country's local time, with its zone label (Brazil: Brasília time)."""
    from .countries import profile
    p = profile(country_id)
    local = dt.astimezone(p.zone)
    hhmm = local.strftime("%H:%M")
    if lang == "en":
        return f"{fmt_date(local, lang)}, {hhmm} {p.tz_label['en']}"
    return f"{fmt_date(local, lang)}, {hhmm} ({p.tz_label[lang]})"


def fmt_datetime_brt(dt, lang: str) -> str:
    """Brazil (kept for callers that predate the other countries)."""
    return fmt_datetime_local(dt, lang, "BR")


def fmt_pct(x: float | None, lang: str) -> str:
    if x is None:
        return "—"
    return f"{round(x * 100)}%"


def fmt_num(v: float, lang: str) -> str:
    if v == int(v):
        s = f"{int(v):,}"
    else:
        s = f"{v:,.1f}"
    if lang in ("pt", "es"):
        s = s.replace(",", "§").replace(".", ",").replace("§", ".")
    return s
