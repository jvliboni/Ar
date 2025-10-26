import sys
import numpy as np
import pyvista as pv
from PySide6 import QtWidgets, QtCore, QtGui
from pyvistaqt import QtInteractor
from scipy.interpolate import Rbf

# Garante que a resolução da tela seja detectada corretamente
if hasattr(QtCore.Qt, 'AA_EnableHighDpiScaling'):
    QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling, True)
if hasattr(QtCore.Qt, 'AA_UseHighDpiPixmaps'):
    QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_UseHighDpiPixmaps, True)

class TopographyApp(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Analisador Topográfico de Giba 3D - Hospital da Baleia")
        self.setGeometry(100, 100, 1600, 900)

        # --- Armazenamento de Dados ---
        self.mesh_pre = None
        self.mesh_post = None
        self.mesh_post_original = None
        self.points_pre = []
        self.points_post = []
        self.actors_pre = {}
        self.actors_post = {}

        # Estado da UI
        self.marking_mode = None # 'pre', 'post', 'extra'

        self.init_ui()
        self.update_ui_state() # Define o estado inicial da UI

    def init_ui(self):
        main_widget = QtWidgets.QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QtWidgets.QHBoxLayout()
        main_widget.setLayout(main_layout)

        control_panel = self.create_control_panel()
        main_layout.addWidget(control_panel, 1)

        view_layout = QtWidgets.QHBoxLayout()
        self.plotter_pre = self.create_plotter("Scan Pré-Operatório")
        self.plotter_post = self.create_plotter("Scan Pós-Operatório")
        view_layout.addWidget(self.plotter_pre.interactor)
        view_layout.addWidget(self.plotter_post.interactor)
        main_layout.addLayout(view_layout, 4)

        # Carregar e aplicar a folha de estilos
        try:
            with open("styles.qss", "r") as f:
                self.setStyleSheet(f.read())
        except FileNotFoundError:
            print("Aviso: Arquivo 'styles.qss' não encontrado. Usando estilo padrão.")

    def create_plotter(self, title):
        plotter = QtInteractor(self)
        plotter.set_background('white')
        plotter.add_text(title, position='upper_left', color='black', font_size=12)
        return plotter

    def create_control_panel(self):
        panel = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout()
        panel.setLayout(layout)
        panel.setMaximumWidth(400)

        # --- Logo ---
        logo_label = QtWidgets.QLabel()
        try:
            pixmap = QtGui.QPixmap("1000169551.jpg")
            logo_label.setPixmap(pixmap.scaledToWidth(150, QtCore.Qt.TransformationMode.SmoothTransformation))
            logo_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(logo_label)
        except Exception:
            print("Arquivo de logo '1000169551.jpg' não encontrado.")


        # --- Painel de Instruções ---
        self.instruction_label = QtWidgets.QLabel("Bem-vindo! Carregue um scan para começar.")
        self.instruction_label.setObjectName("instruction_label")
        self.instruction_label.setWordWrap(True)
        layout.addWidget(self.instruction_label)

        # --- Grupos de Ações ---
        layout.addWidget(self.create_load_group())
        layout.addWidget(self.create_mark_group())
        layout.addWidget(self.create_align_group())
        layout.addWidget(self.create_calc_group())
        layout.addWidget(self.create_results_group())

        self.btn_reset = QtWidgets.QPushButton("Resetar Tudo")
        self.btn_reset.setObjectName("btn_reset")
        self.btn_reset.setToolTip("Limpa todos os dados e reinicia o aplicativo.")
        self.btn_reset.clicked.connect(self.reset_all)
        layout.addWidget(self.btn_reset)

        layout.addStretch()
        return panel

    def create_load_group(self):
        group = QtWidgets.QGroupBox("1. Carregar Arquivos (.ply)")
        layout = QtWidgets.QVBoxLayout()
        self.btn_load_pre = QtWidgets.QPushButton("Carregar Scan Pré-op")
        self.btn_load_pre.setToolTip("Abre um arquivo .ply do scan pré-operatório.")
        self.btn_load_pre.clicked.connect(self.load_pre_op)
        layout.addWidget(self.btn_load_pre)
        self.btn_load_post = QtWidgets.QPushButton("Carregar Scan Pós-op")
        self.btn_load_post.setToolTip("Abre um arquivo .ply do scan pós-operatório.")
        self.btn_load_post.clicked.connect(self.load_post_op)
        layout.addWidget(self.btn_load_post)
        group.setLayout(layout)
        return group

    def create_mark_group(self):
        group = QtWidgets.QGroupBox("2. Marcação de Pontos")
        layout = QtWidgets.QVBoxLayout()
        self.btn_mark_pre = QtWidgets.QPushButton("Marcar Pontos Pré-op (0/3)")
        self.btn_mark_pre.setToolTip("Clique para iniciar a marcação dos 3 pontos principais (C7, L5, CIPS-D) no scan pré-op.")
        self.btn_mark_pre.clicked.connect(self.start_marking_pre)
        layout.addWidget(self.btn_mark_pre)
        self.btn_mark_post = QtWidgets.QPushButton("Marcar Pontos Pós-op (0/3)")
        self.btn_mark_post.setToolTip("Clique para iniciar a marcação dos 3 pontos principais no scan pós-op.")
        self.btn_mark_post.clicked.connect(self.start_marking_post)
        layout.addWidget(self.btn_mark_post)
        self.btn_mark_extra = QtWidgets.QPushButton("Marcar Pontos Extras (Avançado)")
        self.btn_mark_extra.setToolTip("Após os 3 pontos principais, use este modo para adicionar mais pontos de referência.")
        self.btn_mark_extra.clicked.connect(self.start_marking_extra)
        layout.addWidget(self.btn_mark_extra)
        group.setLayout(layout)
        return group

    def create_align_group(self):
        group = QtWidgets.QGroupBox("3. Alinhamento")
        layout = QtWidgets.QVBoxLayout()
        self.btn_align = QtWidgets.QPushButton("Alinhar Scans")
        self.btn_align.setToolTip("Alinha o scan pós-operatório ao pré-operatório usando os 3 pontos marcados.")
        self.btn_align.clicked.connect(self.align_scans)
        layout.addWidget(self.btn_align)
        group.setLayout(layout)
        return group

    def create_calc_group(self):
        group = QtWidgets.QGroupBox("4. Cálculo da Giba")
        layout = QtWidgets.QVBoxLayout()
        self.mode_selector = QtWidgets.QComboBox()
        self.mode_selector.addItems(["Modo Padrão (Plano 3 Pontos)", "Modo Avançado (Superfície)"])
        layout.addWidget(self.mode_selector)
        self.btn_calculate = QtWidgets.QPushButton("Calcular Volume e Altura")
        self.btn_calculate.setToolTip("Calcula a giba com base nos pontos marcados e no modo selecionado.")
        self.btn_calculate.clicked.connect(self.calculate_gibbosity)
        layout.addWidget(self.btn_calculate)
        group.setLayout(layout)
        return group

    def create_results_group(self):
        group = QtWidgets.QGroupBox("Resultados")
        layout = QtWidgets.QVBoxLayout()
        self.results_text = QtWidgets.QTextEdit()
        self.results_text.setReadOnly(True)
        self.results_text.setMinimumHeight(150)
        layout.addWidget(self.results_text)
        group.setLayout(layout)
        return group

    def update_ui_state(self):
        self.btn_mark_pre.setEnabled(self.mesh_pre is not None)
        self.btn_mark_post.setEnabled(self.mesh_post is not None)
        self.btn_mark_extra.setEnabled(len(self.points_pre) >= 3)

        can_align = len(self.points_pre) >= 3 and len(self.points_post) == 3 and self.btn_align.isEnabled()
        self.btn_align.setEnabled(can_align)

        can_calculate = len(self.points_pre) >= 3 and self.mesh_post is not None
        self.btn_calculate.setEnabled(can_calculate)

        self.btn_mark_pre.setText(f"Marcar Pontos Pré-op ({len(self.points_pre)}/3)")
        self.btn_mark_post.setText(f"Marcar Pontos Pós-op ({len(self.points_post)}/3)")

        if self.marking_mode == 'pre':
            self.instruction_label.setText("Modo de Marcação (Pré-op): Use a tecla 'p' para marcar os pontos C7, L5 e CIPS-D.")
        elif self.marking_mode == 'post':
            self.instruction_label.setText("Modo de Marcação (Pós-op): Marque os mesmos pontos C7, L5 e CIPS-D.")
        elif self.marking_mode == 'extra':
            self.instruction_label.setText("Modo de Marcação (Extra): Marque pontos adicionais ao redor da giba.")
        elif not self.mesh_pre or not self.mesh_post:
            self.instruction_label.setText("Carregue os scans pré e pós-operatórios para começar.")
        elif len(self.points_pre) < 3:
            self.instruction_label.setText("Agora, marque os 3 pontos de referência no scan pré-operatório.")
        elif len(self.points_post) < 3:
            self.instruction_label.setText("Ótimo! Agora marque os mesmos 3 pontos no scan pós-operatório.")
        elif can_align:
            self.instruction_label.setText("Tudo pronto! Clique em 'Alinhar Scans' para continuar.")
        elif not self.btn_align.isEnabled() and can_calculate:
             self.instruction_label.setText("Scans alinhados. Selecione o modo de cálculo e clique em 'Calcular'.")
        else:
            self.instruction_label.setText("Pronto para os próximos passos.")

    def load_op(self, is_pre_op):
        file_name, _ = QtWidgets.QFileDialog.getOpenFileName(self, f"Abrir Scan {'Pré' if is_pre_op else 'Pós'}-op", "", "PLY Files (*.ply)")
        if not file_name: return

        try:
            mesh = pv.read(file_name)
            mesh.compute_normals(inplace=True)

            if is_pre_op:
                self.mesh_pre = mesh
                plotter = self.plotter_pre
                color = '#D2B48C'
                self.reset_points_pre()
            else:
                self.mesh_post = mesh
                self.mesh_post_original = mesh.copy()
                plotter = self.plotter_post
                color = '#ADD8E6'
                self.reset_points_post()

            plotter.clear_actors()
            plotter.add_mesh(mesh, color=color, smooth_shading=True, specular=0.3)
            plotter.reset_camera()
            self.results_text.append(f"Scan '{file_name.split('/')[-1]}' carregado.")
            self.update_ui_state()

        except Exception as e:
            self.show_error(f"Erro ao carregar malha: {e}")

    def load_pre_op(self):
        self.load_op(is_pre_op=True)

    def load_post_op(self):
        self.load_op(is_pre_op=False)

    def start_marking_pre(self):
        self.marking_mode = 'pre'
        self.plotter_pre.enable_point_picking(self.on_pick, use_picker=True, left_clicking=False, show_message=False)
        self.update_ui_state()

    def start_marking_post(self):
        if len(self.points_post) >= 3:
            self.show_error("Os 3 pontos pós-op já foram marcados. Use 'Resetar' para recomeçar.")
            return
        self.marking_mode = 'post'
        self.plotter_post.enable_point_picking(self.on_pick, use_picker=True, left_clicking=False, show_message=False)
        self.update_ui_state()

    def start_marking_extra(self):
        self.marking_mode = 'extra'
        self.plotter_pre.enable_point_picking(self.on_pick, use_picker=True, left_clicking=False, show_message=False)
        self.update_ui_state()

    def on_pick(self, picked_points):
        if not picked_points: return
        picked_point = np.array(picked_points[0])

        target_plotter = self.plotter_pre if self.marking_mode in ['pre', 'extra'] else self.plotter_post
        target_mesh = self.mesh_pre if self.marking_mode in ['pre', 'extra'] else self.mesh_post
        target_points = self.points_pre if self.marking_mode in ['pre', 'extra'] else self.points_post
        target_actors = self.actors_pre if self.marking_mode in ['pre', 'extra'] else self.actors_post

        if self.marking_mode == 'post' and len(target_points) >= 3:
            target_plotter.disable_picking()
            self.marking_mode = None
            self.update_ui_state()
            return

        closest_idx = target_mesh.find_closest_point(picked_point)
        mesh_point = target_mesh.points[closest_idx]
        target_points.append(mesh_point)

        n_points = len(target_points)
        is_main_point = n_points <= 3 and self.marking_mode != 'extra'

        if is_main_point:
            color, label = [['red', 'C7'], ['green', 'L5'], ['blue', 'CIPS-D']][n_points - 1]
        else:
            color = 'purple'
            label = f'Extra {n_points - 3}'

        sphere = pv.Sphere(radius=target_mesh.length * 0.01, center=mesh_point)
        sphere_actor = target_plotter.add_mesh(sphere, color=color)
        label_actor = target_plotter.add_point_labels([mesh_point], [label], point_size=0, font_size=12, text_color=color, always_visible=True)
        target_actors[label] = [sphere_actor, label_actor]

        if is_main_point and n_points == 3:
            target_plotter.disable_picking()
            self.marking_mode = None

        self.update_ui_state()

    def reset_all(self):
        self.mesh_pre, self.mesh_post, self.mesh_post_original = None, None, None
        self.plotter_pre.clear(), self.plotter_post.clear()
        self.plotter_pre.add_text("Scan Pré-Operatório", position='upper_left', color='black', font_size=12)
        self.plotter_post.add_text("Scan Pós-Operatório", position='upper_left', color='black', font_size=12)
        self.reset_points_pre(), self.reset_points_post()
        self.results_text.clear(), self.results_text.append("Sistema resetado.")
        self.marking_mode = None
        self.btn_align.setEnabled(True) # Re-enable align button on reset
        self.update_ui_state()

    def reset_points_pre(self):
        for actors in self.actors_pre.values(): self.plotter_pre.remove_actor(actors)
        self.points_pre, self.actors_pre = [], {}

    def reset_points_post(self):
        for actors in self.actors_post.values(): self.plotter_post.remove_actor(actors)
        self.points_post, self.actors_post = [], {}

    def show_error(self, message):
        msg = QtWidgets.QMessageBox(self); msg.setIcon(QtWidgets.QMessageBox.Icon.Warning)
        msg.setText(message); msg.setWindowTitle("Erro"); msg.exec()

    def align_scans(self):
        if len(self.points_pre) < 3 or len(self.points_post) < 3:
            self.show_error("Erro: São necessários 3 pontos em cada scan para alinhar.")
            return

        source_points = np.array(self.points_post[:3])
        target_points = np.array(self.points_pre[:3])
        transformation_matrix = pv.procrustes(source_points, target_points)[0]

        self.mesh_post = self.mesh_post_original.copy()
        self.mesh_post.transform(transformation_matrix, inplace=True)

        transformed_points = np.array([transformation_matrix.TransformPoint(p) for p in source_points])

        self.reset_points_post()
        self.plotter_post.clear_actors()
        self.plotter_post.add_mesh(self.mesh_post, color='#ADD8E6', smooth_shading=True, specular=0.3)
        self.plotter_post.add_text("Scan Pós-Operatório (ALINHADO)", position='upper_left', color='black', font_size=12)
        self.plotter_post.add_mesh(self.mesh_pre, color='grey', style='wireframe', opacity=0.1)

        self.points_post = list(transformed_points)
        for i, point in enumerate(self.points_post):
            color, label = [['red', 'C7'], ['green', 'L5'], ['blue', 'CIPS-D']][i]
            sphere = pv.Sphere(radius=self.mesh_pre.length * 0.01, center=point)
            sphere_actor = self.plotter_post.add_mesh(sphere, color=color)
            label_actor = self.plotter_post.add_point_labels([point], [label], point_size=0, font_size=12, text_color='black', always_visible=True)
            self.actors_post[label] = [sphere_actor, label_actor]

        self.plotter_post.camera_position = self.plotter_pre.camera_position
        self.btn_align.setEnabled(False)
        self.update_ui_state()

    def calculate_gibbosity(self):
        if len(self.points_pre) < 3:
            self.show_error("Erro: Marque pelo menos 3 pontos no scan pré-op.")
            return
        is_advanced_mode = self.mode_selector.currentText().startswith("Modo Avançado")
        if is_advanced_mode and len(self.points_pre) < 4:
            self.show_error("Erro Modo Avançado: Marque pontos extras (além dos 3 iniciais).")
            return

        self.results_text.setText("Calculando...")
        QtCore.QCoreApplication.processEvents()

        try:
            points_ref = np.array(self.points_pre)
            p1, p2, p3 = points_ref[0], points_ref[1], points_ref[2]
            normal = np.cross(p2 - p1, p3 - p1)
            normal /= np.linalg.norm(normal)

            if is_advanced_mode:
                main_axis = np.argmax(np.abs(normal))
                u_ax, v_ax = [i for i in range(3) if i != main_axis]
                u, v, w = points_ref[:, u_ax], points_ref[:, v_ax], points_ref[:, main_axis]
                rbf = Rbf(u, v, w, function='thin_plate', smooth=0.01)

                bounds = self.mesh_pre.bounds
                u_grid, v_grid = np.meshgrid(np.linspace(bounds[u_ax*2], bounds[u_ax*2+1], 100),
                                           np.linspace(bounds[v_ax*2], bounds[v_ax*2+1], 100))
                w_grid = rbf(u_grid, v_grid)

                points_3d = np.zeros((u_grid.size, 3))
                points_3d[:, u_ax], points_3d[:, v_ax], points_3d[:, main_axis] = u_grid.flatten(), v_grid.flatten(), w_grid.flatten()

                ref_surface = pv.StructuredGrid()
                ref_surface.points = points_3d
                ref_surface.dimensions = (100, 100, 1)
            else:
                ref_surface = pv.Plane(center=p1, direction=normal, i_size=self.mesh_pre.length * 2, j_size=self.mesh_pre.length * 2)

            for actor_key in ['ref_surface', 'giba']:
                if actor_key in self.actors_pre: self.plotter_pre.remove_actor(self.actors_pre.pop(actor_key))
                if actor_key in self.actors_post: self.plotter_post.remove_actor(self.actors_post.pop(actor_key))

            self.actors_pre['ref_surface'] = self.plotter_pre.add_mesh(ref_surface, color='gray', opacity=0.3, style='wireframe')
            self.actors_post['ref_surface'] = self.plotter_post.add_mesh(ref_surface.copy(), color='gray', opacity=0.3, style='wireframe')

            vol_pre, h_pre, giba_pre = self.calculate_metrics_for_mesh(self.mesh_pre, ref_surface)
            if giba_pre: self.actors_pre['giba'] = self.plotter_pre.add_mesh(giba_pre, color='red', opacity=0.7)

            vol_post, h_post, giba_post = self.calculate_metrics_for_mesh(self.mesh_post, ref_surface)
            if giba_post: self.actors_post['giba'] = self.plotter_post.add_mesh(giba_post, color='green', opacity=0.7)

            vol_corr = vol_pre - vol_post
            h_corr = h_pre - h_post
            vol_perc = (vol_corr / vol_pre * 100) if vol_pre > 1e-6 else 0
            h_perc = (h_corr / h_pre * 100) if h_pre > 1e-6 else 0

            results = (f"--- Resultados ({self.mode_selector.currentText()}) ---\n\n"
                       f"MÉTRICAS PRÉ-OPERATÓRIAS:\n"
                       f"- Altura da Giba: {h_pre:.2f} mm\n"
                       f"- Volume da Giba: {vol_pre / 1000:.2f} cm³\n\n"
                       f"MÉTRICAS PÓS-OPERATÓRIAS:\n"
                       f"- Altura da Giba: {h_post:.2f} mm\n"
                       f"- Volume da Giba: {vol_post / 1000:.2f} cm³\n\n"
                       f"CORREÇÃO:\n"
                       f"- Redução de Altura: {h_corr:.2f} mm ({h_perc:.1f}%)\n"
                       f"- Redução de Volume: {vol_corr / 1000:.2f} cm³ ({vol_perc:.1f}%)")
            self.results_text.setText(results)
        except Exception as e:
            self.show_error(f"Erro no cálculo: {e}\n{traceback.format_exc()}")

    def calculate_metrics_for_mesh(self, mesh, ref_surface):
        giba_mesh = mesh.clip_surface(ref_surface, invert=False)
        if giba_mesh.n_points == 0: return 0, 0, None

        closest_points = ref_surface.project_points_to_plane(giba_mesh.points)
        distances = np.linalg.norm(giba_mesh.points - closest_points, axis=1)
        max_height = np.max(distances)

        volume = 0
        try:
            edges = giba_mesh.extract_feature_edges(boundary_edges=True, non_manifold_edges=False, feature_edges=False, manifold_edges=False)
            if edges.n_points > 2:
                filled = edges.fill_holes(hole_size=self.mesh_pre.length * 10)
                combined = giba_mesh.merge(filled)
                if combined.is_manifold:
                    volume = combined.volume
                else: raise ValueError("Malha não-manifold")
        except Exception:
            volume = giba_mesh.convex_hull().volume
        return volume, max_height, giba_mesh

if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    window = TopographyApp()
    window.show()
    sys.exit(app.exec())