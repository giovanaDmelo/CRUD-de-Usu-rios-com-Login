import sqlite3
from kivy.app import App
from kivy.lang import Builder
from kivy.properties import ObjectProperty, StringProperty
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.popup import Popup
from kivy.core.window import Window

Window.size = (380, 650)

DB = "usuarios.db"


def get_conn():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS usuarios(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            senha TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()

class LoginScreen(Screen):
    email = ObjectProperty(None)
    senha = ObjectProperty(None)

    def login(self):
        app = App.get_running_app()
        e = self.email.text.strip().lower()
        s = self.senha.text.strip()
        if not e or not s:
            app.show_msg("Preencha email e senha")
            return
        if app.validar_login(e, s):
            app.username = app.get_nome_by_email(e) or e
            self.email.text = ""
            self.senha.text = ""
            self.manager.current = "welcome"
        else:
            app.show_msg("Email ou senha incorretos")


class CadastroScreen(Screen):
    nome = ObjectProperty(None)
    email = ObjectProperty(None)
    senha = ObjectProperty(None)
    senha_conf = ObjectProperty(None)

    def salvar(self):
        nome = self.nome.text.strip()
        email = self.email.text.strip().lower()
        senha = self.senha.text
        senha_conf = self.senha_conf.text
        app = App.get_running_app()

        if not nome or not email or not senha:
            app.show_msg("Preencha todos os campos")
            return
        if senha != senha_conf:
            app.show_msg("Senha e confirmação não conferem")
            return
        try:
            app.adicionar_usuario(nome, email, senha)
            app.show_msg("Usuário cadastrado com sucesso!")
            self.nome.text = self.email.text = self.senha.text = self.senha_conf.text = ""
            self.manager.current = "lista"
            self.manager.get_screen("lista").listar_usuarios()
        except sqlite3.IntegrityError:
            app.show_msg("Email já cadastrado")


class ListaScreen(Screen):
    container = ObjectProperty(None)
    busca = ObjectProperty(None)
    sort_by = StringProperty("nome")

    def on_pre_enter(self):
        self.listar_usuarios()

    def listar_usuarios(self, *args):
        q = (self.busca.text or "").strip().lower() if self.busca else ""
        app = App.get_running_app()
        usuarios = app.listar_usuarios(search=q, order_by=self.sort_by)
        self.container.clear_widgets()

        if not usuarios:
            self.container.add_widget(Label(text="Nenhum usuário encontrado"))
            return

        for u in usuarios:
            row = BoxLayout(size_hint_y=None, height=40)
            row.add_widget(Label(text=str(u["id"]), size_hint_x=0.1))
            row.add_widget(Label(text=u["nome"], size_hint_x=0.35))
            row.add_widget(Label(text=u["email"], size_hint_x=0.35))

            btn_edit = Button(text="Editar", size_hint_x=0.1,
                              background_normal='', background_color=(1, 0.4, 0.7, 1))
            btn_delete = Button(text="Excluir", size_hint_x=0.1,
                                background_normal='', background_color=(1, 0.4, 0.7, 1))

            btn_edit.bind(on_release=lambda btn, uid=u["id"]: self.editar(uid))
            btn_delete.bind(on_release=lambda btn, uid=u["id"]: self.confirm_delete(uid))

            row.add_widget(btn_edit)
            row.add_widget(btn_delete)
            self.container.add_widget(row)

    def editar(self, user_id):
        edit_screen = self.manager.get_screen("editar")
        edit_screen.load_user(user_id)
        self.manager.current = "editar"

    def confirm_delete(self, user_id):
        content = BoxLayout(orientation="vertical")
        content.add_widget(Label(text="Deseja realmente excluir o usuário?"))
        b = BoxLayout(size_hint_y=None, height=40)
        btn_sim = Button(text="Sim", background_normal='', background_color=(1, 0.4, 0.7, 1))
        btn_nao = Button(text="Não", background_normal='', background_color=(1, 0.4, 0.7, 1))
        b.add_widget(btn_sim)
        b.add_widget(btn_nao)
        content.add_widget(b)
        popup = Popup(title="Confirmação", content=content, size_hint=(0.8, 0.35))

        btn_sim.bind(on_release=lambda *_: (self.deletar_usuario(user_id), popup.dismiss()))
        btn_nao.bind(on_release=lambda *_: popup.dismiss())
        popup.open()

    def deletar_usuario(self, user_id):
        app = App.get_running_app()
        app.deletar_usuario(user_id)
        self.listar_usuarios()


class EditarScreen(Screen):
    nome = ObjectProperty(None)
    email = ObjectProperty(None)
    senha = ObjectProperty(None)
    user_id = None

    def load_user(self, user_id):
        app = App.get_running_app()
        u = app.get_usuario(user_id)
        if u:
            self.user_id = u["id"]
            self.nome.text = u["nome"]
            self.email.text = u["email"]
            self.senha.text = u["senha"]

    def salvar(self):
        if self.user_id is None:
            return
        nome = self.nome.text.strip()
        email = self.email.text.strip().lower()
        senha = self.senha.text.strip()
        app = App.get_running_app()
        app.editar_usuario(self.user_id, nome, email, senha)
        app.show_msg("Usuário atualizado com sucesso!")
        self.manager.current = "lista"
        self.manager.get_screen("lista").listar_usuarios()


class WelcomeScreen(Screen):
    def on_pre_enter(self):
        app = App.get_running_app()
        self.ids.label_bemvindo.text = f"Bem-vindo(a), {app.username}!"

class UserApp(App):
    username = ""

    def build(self):
        init_db()
        return Builder.load_file("usuarios.kv")

    def show_msg(self, msg):
        popup = Popup(title="Aviso",
                      content=Label(text=msg),
                      size_hint=(0.7, 0.3))
        popup.open()

    def adicionar_usuario(self, nome, email, senha):
        conn = get_conn()
        conn.execute("INSERT INTO usuarios(nome, email, senha) VALUES (?, ?, ?)",
                     (nome, email, senha))
        conn.commit()
        conn.close()

    def listar_usuarios(self, search=None, order_by="nome"):
        conn = get_conn()
        q = f"SELECT * FROM usuarios"
        params = []
        if search:
            q += " WHERE lower(nome) LIKE ? OR lower(email) LIKE ?"
            params = [f"%{search}%", f"%{search}%"]
        if order_by in ("nome", "email"):
            q += f" ORDER BY {order_by}"
        cur = conn.execute(q, params)
        res = cur.fetchall()
        conn.close()
        return res

    def editar_usuario(self, user_id, nome, email, senha):
        conn = get_conn()
        conn.execute("UPDATE usuarios SET nome=?, email=?, senha=? WHERE id=?",
                     (nome, email, senha, user_id))
        conn.commit()
        conn.close()

    def deletar_usuario(self, user_id):
        conn = get_conn()
        conn.execute("DELETE FROM usuarios WHERE id=?", (user_id,))
        conn.commit()
        conn.close()

    def validar_login(self, email, senha):
        conn = get_conn()
        cur = conn.execute("SELECT * FROM usuarios WHERE email=? AND senha=?", (email, senha))
        user = cur.fetchone()
        conn.close()
        return user is not None

    def get_nome_by_email(self, email):
        conn = get_conn()
        cur = conn.execute("SELECT nome FROM usuarios WHERE email=?", (email,))
        row = cur.fetchone()
        conn.close()
        return row["nome"] if row else None

    def get_usuario(self, user_id):
        conn = get_conn()
        cur = conn.execute("SELECT * FROM usuarios WHERE id=?", (user_id,))
        row = cur.fetchone()
        conn.close()
        return row


if __name__ == "__main__":
    UserApp().run()
