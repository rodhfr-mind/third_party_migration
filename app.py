from __future__ import annotations

import ast
import contextlib
import io
import time
from dataclasses import dataclass

import pandas as pd
import streamlit as st
from code_editor import code_editor


st.set_page_config(
    page_title="Migra | Central de migração",
    page_icon="◆",
    layout="wide",
    initial_sidebar_state="collapsed",
)


@dataclass(frozen=True)
class Step:
    title: str
    description: str
    icon: str


STEPS = [
    Step("Origem", "Escolha de onde os dados vêm", "01"),
    Step("Dados", "Envie e revise os arquivos", "02"),
    Step("Mapeamento", "Relacione os campos", "03"),
    Step("Validação", "Corrija inconsistências", "04"),
    Step("Conclusão", "Confirme a migração", "05"),
]

TARGET_FIELDS = [
    "Ignorar campo",
    "Nome completo",
    "E-mail corporativo",
    "CPF",
    "Telefone",
    "Cargo",
    "Departamento",
    "Data de admissão",
    "Status",
]

DEMO_DATA = pd.DataFrame(
    {
        "nome_funcionario": [
            "Marina Costa",
            "Rafael Lima",
            "Camila Rocha",
            "João Mendes",
            "Luana Alves",
        ],
        "email": [
            "marina@empresa.com",
            "rafael@empresa.com",
            "camila.empresa.com",
            "joao@empresa.com",
            "luana@empresa.com",
        ],
        "documento": [
            "123.456.789-00",
            "987.654.321-00",
            "",
            "456.789.123-00",
            "321.654.987-00",
        ],
        "setor": ["Produto", "Vendas", "Pessoas", "Tecnologia", "Financeiro"],
        "data_entrada": [
            "12/02/2022",
            "05/09/2023",
            "18/01/2024",
            "01/06/2021",
            "22/03/2024",
        ],
    }
)

TRANSFORMATION_TEMPLATES = {
    "Personalizado": """# O DataFrame está disponível na variável df.
# Altere df diretamente ou atribua outro DataFrame a result.

df["nome_funcionario"] = df["nome_funcionario"].str.strip().str.title()
result = df
""",
    "Limpar textos": """# Remove espaços extras de todas as colunas de texto.
for coluna in df.select_dtypes(include="object").columns:
    df[coluna] = df[coluna].str.strip()

result = df
""",
    "Remover duplicados": """# Mantém apenas o primeiro registro de cada e-mail.
result = df.drop_duplicates(subset=["email"], keep="first")
""",
    "Corrigir e-mails": """# Normaliza e-mails e remove registros sem formato válido.
df["email"] = df["email"].str.strip().str.lower()
result = df[df["email"].str.contains("@", na=False)]
""",
    "Renomear colunas": """# Ajuste os nomes conforme as colunas do seu arquivo.
result = df.rename(columns={
    "nome_funcionario": "nome",
    "documento": "cpf",
    "setor": "departamento",
})
""",
}


def load_css() -> None:
    with open("styles.css", encoding="utf-8") as css_file:
        st.markdown(f"<style>{css_file.read()}</style>", unsafe_allow_html=True)


def init_state() -> None:
    defaults = {
        "step": 0,
        "source": "Gupy",
        "migration_name": "Migração de colaboradores",
        "data": None,
        "original_data": None,
        "file_name": None,
        "loaded_file_id": None,
        "mapping": {},
        "migration_done": False,
        "transformation_code": TRANSFORMATION_TEMPLATES["Personalizado"],
        "transformation_preview": None,
        "transformation_output": "",
        "transformation_applied": False,
        "editor_revision": 0,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def go_to(step: int) -> None:
    st.session_state.step = max(0, min(step, len(STEPS) - 1))
    st.rerun()


def render_header() -> None:
    left, right = st.columns([5, 2], vertical_alignment="center")
    with left:
        st.markdown(
            """
            <div class="brand">
                <div class="brand-mark">M</div>
                <div>
                    <div class="brand-name">migra</div>
                    <div class="brand-subtitle">Central de migração de dados</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with right:
        st.markdown(
            """
            <div class="secure-pill">
                <span class="secure-dot"></span>
                Ambiente seguro
            </div>
            """,
            unsafe_allow_html=True,
        )
    st.markdown('<div class="header-line"></div>', unsafe_allow_html=True)


def render_progress() -> None:
    current = st.session_state.step
    progress_items = []
    for index, step in enumerate(STEPS):
        state = "active" if index == current else "done" if index < current else ""
        icon = "✓" if index < current else step.icon
        progress_items.append(
            f"""
            <div class="progress-item {state}">
                <div class="step-circle">{icon}</div>
                <div class="step-copy">
                    <strong>{step.title}</strong>
                    <span>{step.description}</span>
                </div>
            </div>
            """
        )
        if index < len(STEPS) - 1:
            line_state = "done" if index < current else ""
            progress_items.append(f'<div class="progress-line {line_state}"></div>')

    st.markdown(
        f'<div class="progress-wrap">{"".join(progress_items)}</div>',
        unsafe_allow_html=True,
    )


def section_intro(eyebrow: str, title: str, description: str) -> None:
    st.markdown(
        f"""
        <div class="section-intro">
            <span class="eyebrow">{eyebrow}</span>
            <h1>{title}</h1>
            <p>{description}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def footer_actions(
    next_label: str = "Continuar",
    next_disabled: bool = False,
    show_back: bool = True,
) -> bool:
    st.markdown('<div class="action-divider"></div>', unsafe_allow_html=True)
    left, spacer, right = st.columns([1.2, 4, 1.6])
    with left:
        if show_back and st.button("← Voltar", use_container_width=True):
            go_to(st.session_state.step - 1)
    with right:
        return st.button(
            f"{next_label}  →",
            type="primary",
            use_container_width=True,
            disabled=next_disabled,
        )


def render_source() -> None:
    section_intro(
        "ETAPA 1 DE 5",
        "Vamos começar pela origem",
        "Selecione o sistema concorrente e dê um nome para identificar esta migração.",
    )

    st.markdown('<div class="form-label">Sistema de origem</div>', unsafe_allow_html=True)
    sources = ["Gupy", "Sólides", "Convenia", "Senior", "Outro sistema"]
    columns = st.columns(5)
    for column, source in zip(columns, sources):
        selected = st.session_state.source == source
        with column:
            if st.button(
                source,
                key=f"source_{source}",
                type="primary" if selected else "secondary",
                use_container_width=True,
            ):
                st.session_state.source = source
                st.rerun()

    st.markdown("<br>", unsafe_allow_html=True)
    migration_name = st.text_input(
        "Nome da migração",
        value=st.session_state.migration_name,
        placeholder="Ex.: Migração de colaboradores - junho",
        help="Use um nome que facilite encontrar esta migração no histórico.",
    )
    st.session_state.migration_name = migration_name

    st.markdown(
        """
        <div class="info-card">
            <div class="info-icon">i</div>
            <div>
                <strong>Seus dados ficam protegidos</strong>
                <p>Os arquivos são usados somente durante a migração e podem ser removidos ao final do processo.</p>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if footer_actions(show_back=False, next_disabled=not migration_name.strip()):
        go_to(1)


def read_uploaded_file(uploaded_file) -> pd.DataFrame:
    file_bytes = uploaded_file.getvalue()
    if uploaded_file.name.lower().endswith(".csv"):
        try:
            return pd.read_csv(io.BytesIO(file_bytes))
        except UnicodeDecodeError:
            return pd.read_csv(io.BytesIO(file_bytes), encoding="latin-1")
    return pd.read_excel(io.BytesIO(file_bytes))


def set_source_data(data: pd.DataFrame, file_name: str, file_id: str) -> None:
    st.session_state.original_data = data.copy(deep=True)
    st.session_state.data = data.copy(deep=True)
    st.session_state.file_name = file_name
    st.session_state.loaded_file_id = file_id
    st.session_state.mapping = {}
    st.session_state.transformation_preview = None
    st.session_state.transformation_output = ""
    st.session_state.transformation_applied = False


def validate_transformation_code(code: str) -> ast.AST:
    tree = ast.parse(code, mode="exec")
    forbidden_nodes = (
        ast.Import,
        ast.ImportFrom,
        ast.Global,
        ast.Nonlocal,
        ast.With,
        ast.AsyncWith,
        ast.ClassDef,
        ast.FunctionDef,
        ast.AsyncFunctionDef,
        ast.Lambda,
        ast.Try,
        ast.Raise,
        ast.Delete,
    )
    forbidden_calls = {
        "breakpoint",
        "compile",
        "eval",
        "exec",
        "globals",
        "help",
        "input",
        "locals",
        "open",
        "vars",
        "__import__",
    }

    for node in ast.walk(tree):
        if isinstance(node, forbidden_nodes):
            raise ValueError(
                "Imports, funções, classes e acesso a arquivos não são permitidos."
            )
        if isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            raise ValueError("Atributos internos do Python não são permitidos.")
        if isinstance(node, ast.Name) and node.id.startswith("__"):
            raise ValueError("Nomes internos do Python não são permitidos.")
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in forbidden_calls
        ):
            raise ValueError(f"A função '{node.func.id}' não é permitida.")
    return tree


def execute_transformation(
    source: pd.DataFrame, code: str
) -> tuple[pd.DataFrame, str]:
    tree = validate_transformation_code(code)
    safe_builtins = {
        "abs": abs,
        "all": all,
        "any": any,
        "bool": bool,
        "dict": dict,
        "enumerate": enumerate,
        "float": float,
        "int": int,
        "len": len,
        "list": list,
        "max": max,
        "min": min,
        "range": range,
        "round": round,
        "set": set,
        "sorted": sorted,
        "str": str,
        "sum": sum,
        "tuple": tuple,
        "zip": zip,
    }
    namespace = {
        "__builtins__": safe_builtins,
        "df": source.copy(deep=True),
        "pd": pd,
    }
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        exec(compile(tree, "<tratamento-avancado>", "exec"), namespace)

    result = namespace.get("result", namespace["df"])
    if not isinstance(result, pd.DataFrame):
        raise TypeError("O código deve manter 'df' ou definir 'result' como DataFrame.")
    if result.columns.duplicated().any():
        raise ValueError("O resultado contém nomes de colunas duplicados.")
    return result.reset_index(drop=True), output.getvalue()


def render_advanced_treatment() -> None:
    data = st.session_state.data
    if data is None:
        return

    with st.expander("⚙ Tratamento avançado com Python", expanded=False):
        st.markdown(
            """
            <div class="advanced-intro">
                <strong>Transforme os dados antes do mapeamento</strong>
                <span>Use <code>df</code> como DataFrame de entrada e atribua o resultado a <code>result</code>.</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.warning(
            "Recurso para operadores autorizados. Imports, arquivos e funções do sistema estão bloqueados."
        )

        template = st.selectbox(
            "Começar com um modelo",
            list(TRANSFORMATION_TEMPLATES),
            key="transformation_template",
        )
        if st.button("Carregar modelo", key="load_transformation_template"):
            st.session_state.transformation_code = TRANSFORMATION_TEMPLATES[template]
            st.session_state.transformation_preview = None
            st.session_state.editor_revision += 1
            st.rerun()

        st.markdown(
            '<div class="code-editor-label">Código Python</div>',
            unsafe_allow_html=True,
        )
        editor_response = code_editor(
            st.session_state.transformation_code,
            lang="python",
            theme="light",
            shortcuts="vscode",
            height="310px",
            allow_reset=False,
            response_mode=["debounce", "blur"],
            options={
                "fontSize": 14,
                "showGutter": True,
                "showLineNumbers": True,
                "showPrintMargin": False,
                "tabSize": 4,
                "useSoftTabs": True,
                "wrap": True,
            },
            props={
                "enableBasicAutocompletion": True,
                "enableLiveAutocompletion": True,
                "enableSnippets": True,
            },
            component_props={
                "style": {
                    "border": "1px solid #cfd4dc",
                    "borderRadius": "10px",
                    "boxShadow": "0 1px 3px rgba(16, 24, 40, 0.08)",
                }
            },
            key=f"python_editor_{st.session_state.editor_revision}",
        )
        if editor_response.get("id"):
            st.session_state.transformation_code = editor_response["text"]
        code = st.session_state.transformation_code
        st.caption(
            "Disponíveis no editor: `df` como DataFrame e `pd` como pandas."
        )

        test_col, apply_col, reset_col = st.columns(3)
        with test_col:
            test_clicked = st.button(
                "Testar transformação",
                type="primary",
                use_container_width=True,
            )
        with apply_col:
            apply_clicked = st.button(
                "Aplicar aos dados",
                use_container_width=True,
                disabled=st.session_state.transformation_preview is None,
            )
        with reset_col:
            reset_clicked = st.button(
                "Restaurar original",
                use_container_width=True,
                disabled=st.session_state.original_data is None,
            )

        if test_clicked:
            try:
                preview, output = execute_transformation(data, code)
                st.session_state.transformation_preview = preview
                st.session_state.transformation_output = output
                st.session_state.transformation_applied = False
                st.rerun()
            except Exception as error:
                st.session_state.transformation_preview = None
                st.error(f"Erro no tratamento: {error}")

        if apply_clicked:
            st.session_state.data = st.session_state.transformation_preview.copy(
                deep=True
            )
            st.session_state.mapping = {}
            st.session_state.transformation_preview = None
            st.session_state.transformation_applied = True
            st.rerun()

        if reset_clicked:
            st.session_state.data = st.session_state.original_data.copy(deep=True)
            st.session_state.mapping = {}
            st.session_state.transformation_preview = None
            st.session_state.transformation_output = ""
            st.session_state.transformation_applied = False
            st.rerun()

        preview = st.session_state.transformation_preview
        if preview is not None:
            before_rows, before_columns = data.shape
            after_rows, after_columns = preview.shape
            st.markdown(
                f"""
                <div class="code-result">
                    <strong>Teste concluído</strong>
                    <span>{before_rows} → {after_rows} linhas · {before_columns} → {after_columns} colunas</span>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.dataframe(preview.head(10), use_container_width=True, hide_index=True)
            if st.session_state.transformation_output:
                st.code(st.session_state.transformation_output, language="text")

        if st.session_state.transformation_applied:
            st.success("Transformação aplicada. O mapeamento usará estes dados.")


def render_upload() -> None:
    section_intro(
        "ETAPA 2 DE 5",
        "Quais dados vamos migrar?",
        f"Exporte os dados do {st.session_state.source} em CSV ou Excel e envie o arquivo abaixo.",
    )

    uploaded_file = st.file_uploader(
        "Arraste seu arquivo aqui",
        type=["csv", "xlsx", "xls"],
        help="Formatos aceitos: CSV, XLSX e XLS. Tamanho máximo recomendado: 50 MB.",
    )

    if uploaded_file:
        try:
            file_id = f"{uploaded_file.name}:{uploaded_file.size}"
            if st.session_state.loaded_file_id != file_id:
                set_source_data(
                    read_uploaded_file(uploaded_file),
                    uploaded_file.name,
                    file_id,
                )
        except Exception as error:
            st.error(f"Não foi possível ler o arquivo: {error}")

    st.markdown(
        '<div class="or-divider"><span>ou teste o fluxo agora</span></div>',
        unsafe_allow_html=True,
    )
    if st.button("Usar arquivo de demonstração", use_container_width=True):
        set_source_data(
            DEMO_DATA,
            "colaboradores_demonstracao.csv",
            "demo-data",
        )
        st.rerun()

    data = st.session_state.data
    if data is not None:
        st.markdown(
            f"""
            <div class="file-card">
                <div class="file-icon">CSV</div>
                <div class="file-details">
                    <strong>{st.session_state.file_name}</strong>
                    <span>{len(data):,} registros · {len(data.columns)} colunas</span>
                </div>
                <div class="file-ok">✓ Pronto</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.dataframe(data.head(5), use_container_width=True, hide_index=True)
        render_advanced_treatment()

    if footer_actions(next_disabled=data is None or data.empty):
        go_to(2)


def suggested_target(column: str) -> str:
    normalized = column.lower().strip()
    suggestions = {
        "nome": "Nome completo",
        "name": "Nome completo",
        "email": "E-mail corporativo",
        "mail": "E-mail corporativo",
        "cpf": "CPF",
        "documento": "CPF",
        "telefone": "Telefone",
        "phone": "Telefone",
        "cargo": "Cargo",
        "setor": "Departamento",
        "departamento": "Departamento",
        "admiss": "Data de admissão",
        "entrada": "Data de admissão",
        "status": "Status",
    }
    for term, target in suggestions.items():
        if term in normalized:
            return target
    return "Ignorar campo"


def render_mapping() -> None:
    section_intro(
        "ETAPA 3 DE 5",
        "Relacione os campos",
        "Confira como cada coluna do arquivo será cadastrada na sua empresa.",
    )

    data = st.session_state.data
    if data is None:
        go_to(1)
        return

    st.markdown(
        f"""
        <div class="mapping-header">
            <span>CAMPO NO {st.session_state.source.upper()}</span>
            <span>CAMPO NA SUA EMPRESA</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    mapped_count = 0
    for index, column_name in enumerate(data.columns):
        left, arrow, right = st.columns([4, 0.6, 4], vertical_alignment="center")
        with left:
            example = str(data[column_name].dropna().iloc[0]) if not data[column_name].dropna().empty else "Sem exemplo"
            st.markdown(
                f"""
                <div class="source-field">
                    <strong>{column_name}</strong>
                    <span>Ex.: {example[:42]}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with arrow:
            st.markdown('<div class="map-arrow">→</div>', unsafe_allow_html=True)
        with right:
            default = st.session_state.mapping.get(column_name, suggested_target(column_name))
            selection = st.selectbox(
                f"Destino para {column_name}",
                TARGET_FIELDS,
                index=TARGET_FIELDS.index(default),
                key=f"mapping_{index}_{column_name}",
                label_visibility="collapsed",
            )
            st.session_state.mapping[column_name] = selection
            if selection != "Ignorar campo":
                mapped_count += 1

    st.markdown(
        f'<div class="mapping-summary"><strong>{mapped_count}</strong> de {len(data.columns)} campos serão importados</div>',
        unsafe_allow_html=True,
    )

    if footer_actions(next_disabled=mapped_count == 0):
        go_to(3)


def find_issues(data: pd.DataFrame) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    reverse_mapping = {
        target: source
        for source, target in st.session_state.mapping.items()
        if target != "Ignorar campo"
    }

    email_column = reverse_mapping.get("E-mail corporativo")
    if email_column and email_column in data:
        for index, value in data[email_column].items():
            if pd.isna(value) or "@" not in str(value):
                issues.append(
                    {
                        "linha": str(index + 2),
                        "campo": "E-mail corporativo",
                        "valor": "" if pd.isna(value) else str(value),
                        "problema": "E-mail inválido ou ausente",
                    }
                )

    name_column = reverse_mapping.get("Nome completo")
    if name_column and name_column in data:
        for index, value in data[name_column].items():
            if pd.isna(value) or not str(value).strip():
                issues.append(
                    {
                        "linha": str(index + 2),
                        "campo": "Nome completo",
                        "valor": "",
                        "problema": "Campo obrigatório",
                    }
                )
    return issues


def render_validation() -> None:
    section_intro(
        "ETAPA 4 DE 5",
        "Revise antes de migrar",
        "Analisamos seu arquivo e destacamos os registros que merecem atenção.",
    )

    data = st.session_state.data
    issues = find_issues(data)
    valid_count = max(len(data) - len({issue["linha"] for issue in issues}), 0)

    col1, col2, col3 = st.columns(3)
    metrics = [
        (col1, len(data), "Registros encontrados", "purple"),
        (col2, valid_count, "Prontos para migrar", "green"),
        (col3, len(issues), "Alertas encontrados", "orange"),
    ]
    for column, value, label, color in metrics:
        with column:
            st.markdown(
                f"""
                <div class="metric-card {color}">
                    <strong>{value}</strong>
                    <span>{label}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

    if issues:
        st.markdown("### Alertas")
        st.dataframe(pd.DataFrame(issues), use_container_width=True, hide_index=True)
        ignore_issues = st.checkbox(
            "Estou ciente e quero migrar somente os registros válidos",
            value=False,
        )
    else:
        st.success("Tudo certo. Nenhuma inconsistência foi encontrada.")
        ignore_issues = True

    if footer_actions(next_disabled=not ignore_issues):
        go_to(4)


def render_conclusion() -> None:
    data = st.session_state.data
    issues = find_issues(data)
    invalid_rows = {issue["linha"] for issue in issues}
    valid_count = max(len(data) - len(invalid_rows), 0)

    if st.session_state.migration_done:
        st.markdown(
            """
            <div class="success-hero">
                <div class="success-check">✓</div>
                <span class="eyebrow">MIGRAÇÃO CONCLUÍDA</span>
                <h1>Seus dados chegaram com sucesso</h1>
                <p>A importação foi finalizada e os registros já estão disponíveis na sua empresa.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Importados", valid_count)
        with col2:
            st.metric("Não importados", len(invalid_rows))
        with col3:
            st.metric("Origem", st.session_state.source)

        report = pd.DataFrame(
            {
                "Métrica": ["Migração", "Arquivo", "Origem", "Registros importados", "Registros ignorados"],
                "Valor": [
                    st.session_state.migration_name,
                    st.session_state.file_name,
                    st.session_state.source,
                    valid_count,
                    len(invalid_rows),
                ],
            }
        )
        st.download_button(
            "Baixar relatório da migração",
            data=report.to_csv(index=False).encode("utf-8"),
            file_name="relatorio_migracao.csv",
            mime="text/csv",
            use_container_width=True,
        )
        if st.button("Iniciar nova migração", type="primary", use_container_width=True):
            for key in list(st.session_state.keys()):
                del st.session_state[key]
            st.rerun()
        return

    section_intro(
        "ETAPA 5 DE 5",
        "Tudo pronto para começar",
        "Confira o resumo. A migração será iniciada somente após sua confirmação.",
    )

    summary = [
        ("Migração", st.session_state.migration_name),
        ("Sistema de origem", st.session_state.source),
        ("Arquivo", st.session_state.file_name),
        ("Registros válidos", str(valid_count)),
        ("Campos mapeados", str(sum(value != "Ignorar campo" for value in st.session_state.mapping.values()))),
    ]
    summary_html = "".join(
        f'<div class="summary-row"><span>{label}</span><strong>{value}</strong></div>'
        for label, value in summary
    )
    st.markdown(f'<div class="summary-card">{summary_html}</div>', unsafe_allow_html=True)

    confirmed = st.checkbox(
        "Confirmo que revisei os dados e autorizo o início da migração."
    )
    if footer_actions(next_label="Iniciar migração", next_disabled=not confirmed):
        with st.spinner("Migrando dados com segurança..."):
            progress = st.progress(0)
            for value in range(0, 101, 20):
                time.sleep(0.12)
                progress.progress(value)
        st.session_state.migration_done = True
        st.rerun()


def main() -> None:
    load_css()
    init_state()
    render_header()
    render_progress()

    renderers = [
        render_source,
        render_upload,
        render_mapping,
        render_validation,
        render_conclusion,
    ]
    with st.container(border=True):
        renderers[st.session_state.step]()

    st.markdown(
        """
        <div class="page-footer">
            Migração protegida por criptografia · Seus dados não são compartilhados
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
