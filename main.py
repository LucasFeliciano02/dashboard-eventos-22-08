from functools import wraps

from flask import (
    render_template, redirect, url_for, request, flash, abort,
    session, g
)
from werkzeug.security import generate_password_hash, check_password_hash

from config import app
from models import *           
from formulario import FormularioEvento

"""
Dependências:
pip install flask flask-wtf flask_sqlalchemy werkzeug
(sem flask-login)
"""

def get_current_user():
    uid = session.get('user_id')
    if not uid:
        return None
    return User.query.get(uid)

def log_in(user, remember=False):
    session['user_id'] = user.id
    session.permanent = bool(remember)

def log_out():
    session.pop('user_id', None)

def login_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash('Faça login para continuar.', 'warning')
            return redirect(url_for('login', next=request.path))
        return view_func(*args, **kwargs)
    return wrapped

@app.before_request
def load_logged_in_user():
    g.user = get_current_user()

@app.context_processor
def inject_user():
    return {'user': g.user}


@app.route('/')
def home():
    return render_template('index.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    from forms import RegisterForm

    formulario = RegisterForm()

    if formulario.validate_on_submit():
        usu = formulario.username.data.strip()
        sen = formulario.password.data

        usu_ex = User.query.filter_by(username=usu).first()
        if usu_ex:
            flash('Usuário já existe.', 'danger')
            return redirect(url_for('register'))

        novo_usuario = User(username=usu, password=generate_password_hash(sen))
        db.session.add(novo_usuario)
        db.session.commit()
        flash('Usuário criado! Faça login.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html', form=formulario)


@app.route('/login', methods=['GET', 'POST'])
def login():
    from forms import LoginForm

    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data.strip()).first()

        if user and check_password_hash(user.password, form.password.data):
            remember = getattr(form, 'remember', None)
            remember_val = bool(remember.data) if remember is not None else False

            log_in(user, remember=remember_val)
            flash('Login realizado com sucesso!', 'success')
            prox = request.args.get('next')
            return redirect(prox or url_for('dashboard'))
        else:
            flash('Usuário ou senha inválidos.', 'danger')

    return render_template('login.html', form=form)


@app.route('/logout')
@login_required
def logout():
    log_out()
    flash('Você saiu da conta.', 'info')
    return redirect(url_for('login'))


@app.route('/dashboard')
@login_required
def dashboard():
    todos_eventos = Evento.query.order_by(Evento.dataEvento.asc()).all()

    # eventos do usuário logado
    meus_eventos = (Evento.query
                    .filter_by(id_usuario=g.user.id)
                    .order_by(Evento.dataEvento.asc())
                    .all())

    return render_template('dashboard.html',
                           todos_eventos=todos_eventos,
                           meus_eventos=meus_eventos)


@app.route('/create_event', methods=['GET', 'POST'])
@login_required
def create_event():
    formulario = FormularioEvento()

    if formulario.validate_on_submit():
        nome = formulario.nome.data
        desc = formulario.descricao.data
        dat = formulario.data.data

        novoEvento = Evento(
            nome=nome,
            descricao=desc,
            dataEvento=dat,
            id_usuario=g.user.id   
        )
        db.session.add(novoEvento)
        db.session.commit()

        flash('Evento criado!', 'success')
        return redirect(url_for('dashboard'))

    return render_template('create_event.html', form=formulario)


@app.route('/edit_event/<int:event_id>', methods=['GET', 'POST'])
@login_required
def edit_event(event_id):
    evento = Evento.query.get_or_404(event_id)

    if evento.id_usuario != g.user.id:
        flash('Você não tem permissão para editar este evento.', 'danger')
        return redirect(url_for('dashboard'))

    # Pré-preenche o form com os dados do evento
    form = FormularioEvento(obj=evento)

    if form.validate_on_submit():
        evento.nome = form.nome.data
        evento.descricao = form.descricao.data
        evento.dataEvento = form.data.data

        db.session.commit()
        flash('Evento atualizado com sucesso!', 'success')
        return redirect(url_for('dashboard'))

    return render_template('edit_event.html', form=form, evento=evento)


@app.route('/delete_event/<int:event_id>', methods=['GET', 'POST'])
@login_required
def delete_event(event_id):
    evento = Evento.query.get_or_404(event_id)

    if evento.id_usuario != g.user.id:
        flash('Você não tem permissão para excluir este evento.', 'danger')
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        db.session.delete(evento)
        db.session.commit()
        flash('Evento excluído com sucesso!', 'warning')
        return redirect(url_for('dashboard'))

    return render_template('delete_event.html', event=evento)


@app.route('/perfil')
@login_required
def perfil_me():
    # vai para /perfil/<seu-username>
    return redirect(url_for('perfil', username=g.user.username))


@app.route('/perfil/<username>')
def perfil(username):
    user = User.query.filter_by(username=username).first()
    if not user:
        abort(404)

    # Eventos do dono do perfil
    eventos_usuario = (Evento.query
                       .filter_by(id_usuario=user.id)
                       .order_by(Evento.dataEvento.desc())
                       .all())

    is_owner = g.user is not None and g.user.id == user.id

    return render_template('perfil.html',
                           usuario=user,         
                           eventos=eventos_usuario,
                           is_owner=is_owner)


if __name__ == '__main__':
    app.run(debug=True)
