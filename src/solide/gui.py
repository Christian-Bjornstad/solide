from __future__ import annotations
import copy
import json
from pathlib import Path
import re
import time
import tempfile
import uuid
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QUrl, QSize, QByteArray, QTimer
from PyQt6.QtGui import QColor, QStandardItemModel, QStandardItem, QDesktopServices, QFontDatabase, QIcon, QPixmap, QPainter,QFont
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import (QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel,
    QPushButton, QListWidget, QStackedWidget, QFileDialog, QMessageBox, QLineEdit,
    QComboBox, QTableView, QHeaderView, QTextEdit, QCheckBox, QFormLayout, QSplitter,QSpinBox,
    QDialog, QDialogButtonBox, QGroupBox, QAbstractItemView, QProgressBar,QTabWidget,QPlainTextEdit,QListWidgetItem,QScrollArea,QLayout,QFrame,QGridLayout,QMenu)
from .models import Session, Variant
from . import __version__
from .analyses import add_analysis,ensure_analyses,analysis_scoped_session,rename_analysis_sample
from .annotations import source_row_groups,annotation_resolution_current
from .import_dialog import SampleImportDialog,OumLineEdit
from .sample_identity import normalize_oum,valid_oum
from .importing import load_file
from .quality import qc_flags, review_reasons
from .proximity import nearby_variants,igv_message,IGV_DISTANCE_BP
from .session import load_session, atomic_write
from .table_model import VariantTableModel, VariantProxy, SpreadsheetView, SelectionDelegate
from .selection_header import SelectionHeader
from .manual_variant_dialog import ManualVariantDialog
from .manual_variants import add_manual_variant
from .reporting import export_analysis, STATUS
from .evidence import SOURCES, QueueControl, run_queue, evidence_is_current
from .evidence import cosmic_attempt_summary, build_search_plan, assess_evidence, source_applies, evidence_summary_text, legacy_franklin_classification
from .assessment import AssessmentDialog,save_assessment
from .appearance import light_palette,text_pixels
from .ui_settings import read_ui_settings
from .accounts import ACCOUNT_PROVIDERS, browser_credentials, read_password, write_password, remove_password
from .activity import ActivityLog
from .localtime import oslo_now, oslo_text
from .nomenclature import apply_confirmed_normalization,display_identity
from ._vendor.archer.services.browser_review import BrowserReviewService, BrowserReviewCancelled

ASSETS=Path(__file__).with_name('assets')

STYLE='''
QWidget { font-family: "Segoe UI"; font-size: 16px; color: #243128; }
QMainWindow, QStackedWidget { background: #F5F7F4; }
QDialog, QMessageBox, QMenu { background: white; color: #243128; }
QComboBox QAbstractItemView { background: white; color: #243128; selection-background-color: #425B3D; selection-color: white; border: 1px solid #CBD5C5; padding: 4px; }
QComboBox QAbstractItemView::item { min-height: 32px; padding: 4px 8px; }
QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: top right; width: 32px; border: 0; background: transparent; }
QComboBox::down-arrow { image: url("__ASSETS__/chevron-down.svg"); width: 16px; height: 16px; }
QMenu::item { padding: 10px 18px; }
QMenu::item:selected { background: #425B3D; color: white; }
QWidget#rail { background: white; border-right: 1px solid #E1E7DE; }
QLabel#brand { color: #425B3D; font-size: 25px; font-weight: 700; letter-spacing: 2px; }
QLabel#title { font-size: 28px; font-weight: 600; }
QLabel#subtitle { color: #53634D; background: #EAF0E6; padding: 9px 14px; border-radius: 8px; }
QLabel#status { color: #596454; font-size: 14px; padding-top: 8px; }
QListWidget#nav { background: transparent; border: 0; outline: 0; }
QListWidget#nav::item { padding: 13px 10px; margin: 4px 0; border-radius: 8px; }
QListWidget#nav::item:selected { background: #425B3D; color: white; font-weight: 600; }
QListWidget#nav::item:hover:!selected { background: #EDF3E8; }
QListWidget#samples { background: transparent; border: 0; outline: 0; }
QListWidget#samples::item { padding: 8px; margin: 3px 0; border-radius: 8px; }
QListWidget#samples::item:selected { background: #EAF0E6; color: #243128; }
QListWidget#samples::item:hover { background: #F2F5EF; }
QListWidget#samples:focus { border: 1px solid #425B3D; }
QPushButton { background: white; border: 1px solid #CBD5C5; border-radius: 8px; padding: 10px 16px; min-height: 22px; }
QPushButton:hover { background: #EAF0E6; border-color: #425B3D; }
QPushButton:focus, QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QTableView:focus { border: 2px solid #425B3D; }
QPushButton#primary { background: #425B3D; color: white; border-color: #425B3D; font-weight: 600; }
QPushButton#primary:hover { background: #34492F; }
QPushButton#primary:disabled { background: #E8ECE5; color: #667260; border-color: #D6DED2; }
QPushButton:disabled { background: #E8ECE5; color: #667260; border-color: #D6DED2; }
QLineEdit, QComboBox, QSpinBox { background: white; color: #243128; border: 1px solid #CBD5C5; padding: 8px 10px; border-radius: 8px; min-height: 24px; }
QComboBox { padding-right: 36px; }
QLineEdit { placeholder-text-color: #596454; }
QTextEdit, QPlainTextEdit, QTableView { background: white; border: 1px solid #DEE5DA; border-radius: 8px; selection-background-color: #DCE8D5; selection-color: #1F2A22; }
QTextEdit, QPlainTextEdit { padding: 10px; }
QTableView { alternate-background-color: #FAFBF9; gridline-color: #EEF1EB; }
QHeaderView::section { background: #EDF2E9; padding: 10px; border: 0; border-bottom: 1px solid #DEE5DA; font-weight: 600; }
QGroupBox { background: white; border: 1px solid #DEE5DA; border-radius: 10px; margin-top: 12px; padding: 20px; }
QGroupBox::title { subcontrol-origin: margin; left: 18px; padding: 0 6px; font-weight: 600; }
QGroupBox#settingsCard { margin-top: 0; padding: 12px; }
QGroupBox#databaseChoices { margin-top: 8px; padding: 6px; }
QScrollArea { border: 0; background: transparent; }
QWidget#settingsContent { background: #F5F7F4; }
QWidget#searchContent { background: #F5F7F4; }
QScrollBar:vertical { background: #F5F7F4; width: 12px; margin: 0; border: 0; }
QScrollBar::handle:vertical { background: #CBD5C5; border: 3px solid #F5F7F4; border-radius: 6px; min-height: 36px; }
QScrollBar::handle:vertical:hover { background: #9BAE92; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; border: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QLabel#settingsHeading { font-weight: 600; color: #36582C; padding-bottom: 8px; }
QTabWidget::pane { background: white; border: 1px solid #DEE5DA; border-radius: 8px; }
QTabBar::tab { background: transparent; color: #596454; padding: 10px 18px; border-bottom: 2px solid transparent; }
QTabBar::tab:selected { color: #425B3D; border-bottom: 2px solid #425B3D; font-weight: 600; }
QTabBar::tab:hover { background: #EAF0E6; }
QSplitter::handle { background: #E1E7DE; }
QToolTip { background: #243128; color: white; border: 0; padding: 8px; }
QCheckBox { spacing: 8px; padding: 5px; }
QCheckBox::indicator { width: 17px; height: 17px; background: white; border: 1px solid #9BAE92; border-radius: 4px; }
QCheckBox::indicator:checked { background: #425B3D; border-color: #425B3D; image: url("__ASSETS__/check.svg"); }
QCheckBox::indicator:hover { border-color: #425B3D; }
QCheckBox::indicator:disabled { background: #E8ECE5; border-color: #D6DED2; }
QCheckBox:focus { outline: 1px solid #425B3D; }
QProgressBar { border: 1px solid #D6DED2; background: white; color: #243128; min-height: 30px; border-radius: 4px; text-align: center; }
QProgressBar::chunk { background: #C3D5B9; }
'''.replace('__ASSETS__',ASSETS.as_posix())


def navigation_icon(path):
    icon=QIcon()
    for mode,color in ((QIcon.Mode.Normal,'#53634D'),(QIcon.Mode.Selected,'#FFFFFF')):
        svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><g fill="none" stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{path}</g></svg>'
        pixmap=QPixmap(24,24);pixmap.fill(Qt.GlobalColor.transparent)
        painter=QPainter(pixmap);QSvgRenderer(QByteArray(svg.encode())).render(painter);painter.end()
        icon.addPixmap(pixmap,mode)
    return icon


class Worker(QThread):
    result=pyqtSignal(object)
    error=pyqtSignal(str)
    def __init__(self,fn):
        super().__init__();self.fn=fn
    def run(self):
        try:self.result.emit(self.fn())
        except Exception as exc:self.error.emit(str(exc))


class LoginWorker(Worker):
    def __init__(self,source,username,password,credentials):
        super().__init__(self.check_login)
        self.source=source;self.username=username;self.password=password;self.credentials=credentials
    def check_login(self):
        try:
            service=BrowserReviewService(profile_root=Path.home()/'.solide'/'browser_profiles',
                browser_background=False,stop_requested=self.isInterruptionRequested,**self.credentials)
            message=service.open_login(self.source,maximum_minutes=5)
            return {'confirmed':bool(service.login_confirmed),
                'credentials_verified':bool(getattr(service,'login_credentials_verified',False)),'message':message}
        except BrowserReviewCancelled:
            return {'confirmed':False,'message':f'{self.source}: Innlogging avbrutt.'}
        finally:self.credentials.clear()


class EvidenceWorker(QThread):
    evidence=pyqtSignal(str,str,object)
    progress=pyqtSignal(str)
    error=pyqtSignal(str)
    outcome=pyqtSignal(str)
    plan_changed=pyqtSignal(object)
    identity_resolved=pyqtSignal(str,object)
    def __init__(self,session,sources,root,control,background,plan=None,credentials=None,*,expand_after_normalization=True):
        super().__init__();self.session=copy.deepcopy(session);self.sources=sources
        self.root=root;self.control=control;self.background=background
        self.plan=plan;self.credentials=credentials or {}
        self.expand_after_normalization=expand_after_normalization
    def run(self):
        try:
            run_queue(self.session,self.sources,self.root,self.control,self.evidence.emit,
                      self.progress.emit,self.background,plan=self.plan,credentials=self.credentials,
                      plan_changed=self.plan_changed.emit,expand_after_normalization=self.expand_after_normalization,
                      identity_resolved=self.identity_resolved.emit)
            self.outcome.emit('Search complete. Review source status before reporting.')
        except BrowserReviewCancelled:self.outcome.emit('Stopped. Completed results retained.')
        except Exception as exc:self.error.emit(str(exc))


def table(model,view_class=QTableView):
    widget=view_class();widget.setModel(model);widget.setSortingEnabled(True)
    widget.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    widget.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    widget.setAlternatingRowColors(True);widget.setShowGrid(False);widget.verticalHeader().setDefaultSectionSize(36)
    widget.verticalHeader().hide();widget.horizontalHeader().setStretchLastSection(True)
    return widget


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        # Offscreen Qt on Windows has an empty font database; register system fonts
        # so test renders use the same readable typeface as the desktop app.
        if 'Segoe UI' not in QFontDatabase.families():
            for font in ('segoeui.ttf','segoeuib.ttf'):
                path=Path('C:/Windows/Fonts')/font
                if path.is_file():QFontDatabase.addApplicationFont(str(path))
        self.session=Session();self.session_path=None;self.dirty=False;self.active_analysis_id=None
        self.active=None;self.workers=[];self.control=None;self.current_variant=None
        self.run_plan=set();self.run_done=set();self.run_id=None;self.run_started=0;self.run_state='Idle'
        self.run_history_saved=set();self.igv_acknowledged=set()
        self.temporary_workspace=tempfile.TemporaryDirectory(prefix='solide-')
        try:self.activity=ActivityLog(Path(self.temporary_workspace.name)/'activity.log')
        except OSError:self.activity=None
        self.last_export_directory=None
        self.config_path=Path.home()/'.solide'/'ui_config.json'
        self.config=read_ui_settings(self.config_path)
        self.login_verified=set();self.close_after_login=False
        self.setWindowTitle(f'Solide {__version__} | Variant review');self.setWindowIcon(QIcon(str(ASSETS/'solide.ico')));self.resize(1440,940)
        self.setMinimumSize(1050,700);self.setPalette(light_palette());self.setStyleSheet(STYLE)
        central=QWidget();self.setCentralWidget(central)
        horizontal=QHBoxLayout(central);horizontal.setContentsMargins(0,0,0,0);horizontal.setSpacing(0)
        rail=QWidget();rail.setObjectName('rail');rail.setFixedWidth(190)
        rail_layout=QVBoxLayout(rail);rail_layout.setContentsMargins(16,30,16,24);rail_layout.setSpacing(12)
        brand=QLabel('SOLIDE');brand.setObjectName('brand');rail_layout.addWidget(brand)
        self.nav=QListWidget();self.nav.setObjectName('nav')
        icons=[
            '<path d="M12 3v12m-4-4 4 4 4-4M4 15v5h16v-5"/>',
            '<path d="M12 3 4 6v6c0 5 8 9 8 9s8-4 8-9V6zM8 12l3 3 5-6"/>',
            '<path d="M8 3c12 4-4 14 8 18M16 3C4 7 20 17 8 21M8 6h8M8 12h8M8 18h8"/>',
            '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 4 16 4 16 0V5M4 12c0 4 16 4 16 0"/>',
            '<path d="M6 3h9l4 4v14H6zM14 3v5h5M9 12h7M9 16h7"/>',
            '<circle cx="12" cy="12" r="4"/><path d="M12 2v3m0 14v3M2 12h3m14 0h3M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2"/>']
        self.nav.setIconSize(QSize(20,20))
        for label,path in zip(['Import','Variants','Searches','Settings'],[icons[i] for i in (0,2,3,5)]):
            self.nav.addItem(QListWidgetItem(navigation_icon(path),label))
        self.nav.setFixedHeight(230);rail_layout.addWidget(self.nav)
        self.sample_list=QListWidget();self.sample_list.setObjectName('samples');self.sample_list.setWordWrap(True)
        self.sample_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.sample_list.setAccessibleName('Imported samples');self.sample_list.currentRowChanged.connect(self.choose_sample)
        rail_layout.addWidget(self.sample_list,1)
        horizontal.addWidget(rail)
        body=QWidget();vertical=QVBoxLayout(body);vertical.setContentsMargins(28,25,28,18)
        header=QHBoxLayout()
        self.title=QLabel('Import');self.title.setObjectName('title');header.addWidget(self.title);header.addStretch()
        self.summary=QLabel('No files imported');self.summary.setObjectName('subtitle');header.addWidget(self.summary)
        vertical.addLayout(header)
        analysis_row=QHBoxLayout()
        self.analysis_selector=QComboBox();self.analysis_selector.setAccessibleName('Active analysis')
        self.analysis_selector.hide();self.analysis_context=QLabel('Open a TSV to start.');self.analysis_context.setWordWrap(True);analysis_row.addWidget(self.analysis_context,1)
        self.analysis_edit_btn=self.button('Sample details',self.edit_analysis);analysis_row.addWidget(self.analysis_edit_btn)
        vertical.addLayout(analysis_row)
        self.analysis_selector.currentIndexChanged.connect(self.change_analysis)
        self.pages=QStackedWidget();vertical.addWidget(self.pages,1)
        self.banner=QLabel('Ready');self.banner.setObjectName('status');self.banner.setWordWrap(True)
        vertical.addWidget(self.banner);horizontal.addWidget(body,1)
        self.build_import();self.build_quality();self.build_variants();self.build_evidence();self.build_report();self.build_settings()
        self.consolidate_workspace()
        status_row=QHBoxLayout()
        self.live_status=QLabel('Idle');self.live_status.setWordWrap(True);status_row.addWidget(self.live_status,1)
        self.log_toggle=self.button('Log',lambda:None);self.log_toggle.setCheckable(True);status_row.addWidget(self.log_toggle)
        vertical.insertLayout(vertical.count()-1,status_row)
        self.queue_log=QPlainTextEdit();self.queue_log.setReadOnly(True);self.queue_log.setMaximumBlockCount(2000)
        if self.activity:self.queue_log.setPlainText(self.activity.tail())
        self.queue_log.setMaximumHeight(145);self.queue_log.setPlaceholderText('Activity log')
        vertical.insertWidget(vertical.count()-1,self.queue_log);self.queue_log.hide()
        self.log_toggle.toggled.connect(self.queue_log.setVisible)
        self.run_timer=QTimer(self);self.run_timer.setInterval(1000);self.run_timer.timeout.connect(self.update_run_status)
        self.nav.currentRowChanged.connect(self.navigate);self.nav.setCurrentRow(0)
        self.apply_appearance()
        self.refresh()
        self.record_activity(f'Application started · Solide {__version__}')

    def consolidate_workspace(self):
        original=[self.pages.widget(i) for i in range(self.pages.count())]
        for page in original:self.pages.removeWidget(page)
        workspace=QWidget();layout=QVBoxLayout(workspace);layout.setContentsMargins(0,18,0,0)
        row=QHBoxLayout()
        row.addWidget(self.button('Import files',lambda:self.nav.setCurrentRow(0)))
        row.addWidget(self.add_variant_btn)
        row.addStretch();self.next_btn=self.button('Search selected →',lambda:self.nav.setCurrentRow(2));row.addWidget(self.next_btn)
        self.workspace_view=QComboBox();self.workspace_view.addItems(['Variants','Quality'])
        self.workspace_view.setAccessibleName('Workspace view');row.addWidget(self.workspace_view);layout.addLayout(row)
        self.workspace_pages=QStackedWidget();self.workspace_pages.addWidget(original[2]);self.workspace_pages.addWidget(original[1])
        for page in (original[2],original[1]):page.layout().setContentsMargins(0,0,0,0)
        self.workspace_view.currentIndexChanged.connect(self.workspace_pages.setCurrentIndex)
        self.empty_state=QWidget();layout.addWidget(self.empty_state,1)
        layout.addWidget(self.workspace_pages,1);self.pages.addWidget(original[0]);self.pages.addWidget(workspace)
        searches=original[3];searches.setObjectName('searchContent');search_layout=searches.layout()
        export_row=QHBoxLayout();export_row.addWidget(self.report_btn);export_row.addWidget(self.include_evidence)
        export_row.addStretch();self.exports_toggle=self.button('Exported files',lambda:None)
        self.exports_toggle.setCheckable(True);export_row.addWidget(self.exports_toggle)
        self.open_export_btn=self.button('Open folder',self.open_report_folder)
        self.open_export_btn.setEnabled(False);export_row.addWidget(self.open_export_btn);search_layout.addLayout(export_row)
        self.report_log.setMaximumHeight(110);search_layout.addWidget(self.report_log)
        self.report_log.hide();self.exports_toggle.toggled.connect(self.report_log.setVisible)
        self.report_analysis_label.setParent(searches);self.report_analysis_label.hide()
        original[4].deleteLater()
        search_layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        self.search_scroll=QScrollArea();self.search_scroll.setWidgetResizable(True)
        self.search_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.search_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.search_scroll.setWidget(searches)
        self.pages.addWidget(self.search_scroll);self.pages.addWidget(original[5])
        # Import history is recorded in the common log; retain the widget for the
        # existing import summary handler, without another navigation destination.
        self.import_log.hide()

    def active_session(self):
        if self.active_analysis_id:
            return analysis_scoped_session(self.session,self.active_analysis_id)
        return Session()

    def analysis_label(self,analysis):
        assay=f' · {analysis.assay}' if analysis.assay not in {'Unknown',analysis.profile} else ''
        label=f'{analysis.profile}{assay} · {analysis.patient}'
        peers=[a for a in self.session.analyses if (a.profile,a.assay,a.patient)==(analysis.profile,analysis.assay,analysis.patient)]
        if len(peers)>1:
            label+=f' · {Path(analysis.source_file).name or "Source"} · {peers.index(analysis)+1}'
        return label

    def choose_sample(self,row):
        if self.active or row<0:return
        item=self.sample_list.item(row)
        index=self.analysis_selector.findData(item.data(Qt.ItemDataRole.UserRole))
        if index>=0:
            self.analysis_selector.setCurrentIndex(index)
            if self.nav.currentRow()==0:self.nav.setCurrentRow(1)

    def refresh_samples(self):
        self.sample_list.blockSignals(True);self.sample_list.clear()
        for analysis in self.session.analyses:
            rows=self.session.analysis_variants(analysis.id)
            item=QListWidgetItem(f'{analysis.patient}\n{analysis.profile}')
            item.setData(Qt.ItemDataRole.UserRole,analysis.id)
            item.setToolTip(self.analysis_label(analysis)+'\n'+Path(analysis.source_file).name)
            item.setSizeHint(QSize(0,max(76,self.font().pixelSize()*3+24)));self.sample_list.addItem(item)
            if analysis.id==self.active_analysis_id:self.sample_list.setCurrentItem(item)
        self.sample_list.blockSignals(False)

    def change_analysis(self,*args):
        if self.active:return
        self.active_analysis_id=self.analysis_selector.currentData()
        self.search.blockSignals(True);self.search.clear();self.search.blockSignals(False)
        self.refresh()

    def edit_analysis(self):
        if self.active or not self.active_analysis_id:return
        analysis=self.session.analysis(self.active_analysis_id)
        dialog=QDialog(self);dialog.setWindowTitle('Analysis details');dialog.resize(580,300)
        form=QFormLayout(dialog);patient=OumLineEdit(analysis.patient);patient.setObjectName('sampleId');form.addRow('OUM-nummer',patient)
        form.addRow('Source format',QLabel(analysis.source_format or 'Unknown'))
        source=QLabel(Path(analysis.source_file).name or 'Unknown');source.setWordWrap(True);form.addRow('Source file',source)
        profile=QComboBox();profile.addItems(['Unassigned','OPA','Ion Torrent']);profile.setCurrentText(analysis.profile)
        form.addRow('Report type',profile)
        assay=QLineEdit(analysis.assay if analysis.assay!='Unknown' else '');assay.setPlaceholderText('Assay name')
        form.addRow('Assay',assay);form.addRow('Assembly',QLabel(analysis.assembly))
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel)
        save=buttons.button(QDialogButtonBox.StandardButton.Save)
        patient.textChanged.connect(lambda:save.setEnabled(valid_oum(patient.text())))
        save.setEnabled(valid_oum(patient.text()))
        buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject);form.addRow(buttons)
        if dialog.exec()!=QDialog.DialogCode.Accepted:return
        try:rename_analysis_sample(self.session,analysis.id,patient.text())
        except ValueError as exc:self.notify_error(str(exc));return
        analysis.profile=profile.currentText();analysis.assay=assay.text().strip() or 'Unknown'
        self.session.history.append({'event':'analysis_review','analysis_id':analysis.id,
            'profile':analysis.profile,'assay':analysis.assay,'time':oslo_now().isoformat()})
        self.mark_dirty();self.refresh()

    def confirmed_analysis(self):
        if not self.active_analysis_id:
            self.notify_error('Import an analysis first.');return None
        analysis=self.session.analysis(self.active_analysis_id)
        if analysis.profile=='Unassigned':
            self.edit_analysis()
            if analysis.profile=='Unassigned':
                self.banner.setText('Choose OPA or Ion Torrent in Analysis details.');return None
        return analysis

    def page(self):
        w=QWidget();layout=QVBoxLayout(w);layout.setContentsMargins(0,18,0,0)
        layout.setSpacing(14);self.pages.addWidget(w);return layout

    def button(self,label,fn,primary=False):
        b=QPushButton(label);b.clicked.connect(fn)
        if primary:b.setObjectName('primary')
        return b

    def build_import(self):
        layout=self.page()
        box=QGroupBox('Open a sample');content=QVBoxLayout(box)
        row=QHBoxLayout()
        self.import_btn=self.button('Open TSV…',self.import_files,True);row.addWidget(self.import_btn)
        row.addStretch();self.clear_btn=self.button('Clear files',self.clear_files);row.addWidget(self.clear_btn)
        content.addLayout(row);layout.addWidget(box)
        self.import_model=QStandardItemModel(0,4);self.import_model.setHorizontalHeaderLabels(['Sample','Analysis','File','Rows'])
        self.import_table=table(self.import_model);self.import_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.import_table.doubleClicked.connect(self.open_imported_sample);layout.addWidget(self.import_table,1)
        self.import_log=QPlainTextEdit();self.import_log.setReadOnly(True);self.import_log.hide()

    def build_quality(self):
        layout=self.page()
        self.qc_summary=QLabel();layout.addWidget(self.qc_summary)
        self.qc_summary.setToolTip('All rows are checked: coverage <500, CNV <1, RNAExonTiles NO CALL and RNAExonVariant ABSENT. CNV =1 requires review.')
        self.qc_model=QStandardItemModel(0,7)
        self.qc_model.setHorizontalHeaderLabels(['Patient','Gene','Category','Status','Reason','Type','Source row'])
        self.qc_table=table(self.qc_model);self.qc_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self.qc_table,1)

    def build_variants(self):
        layout=self.page();row=QHBoxLayout()
        self.search=QLineEdit();self.search.setPlaceholderText('Gene, HGVS or sample…')
        self.search.setAccessibleName('Search variants');row.addWidget(self.search,1)
        self.patient_filter=QComboBox();self.patient_filter.setAccessibleName('Filter patient');self.patient_filter.hide()
        self.select_rows_btn=self.button('Bruk markerte rader',self.select_highlighted)
        self.select_rows_btn.setToolTip('Erstatt avkrysningene med radene du har markert i tabellen.')
        row.addWidget(self.select_rows_btn)
        self.clear_selection_btn=self.button('Fjern valg',self.clear_selection);row.addWidget(self.clear_selection_btn)
        self.show_all_rows=QCheckBox('Show all rows');self.show_all_rows.setToolTip('Include absent calls and CNV/RNA quality rows. Original data are always retained.');self.show_all_rows.toggled.connect(self.apply_filter)
        row.addWidget(self.show_all_rows);layout.addLayout(row)
        self.variant_model=VariantTableModel(distance=self.config.get('igv_distance_bp',IGV_DISTANCE_BP));self.variant_model.changed.connect(self.mark_dirty)
        self.proxy=VariantProxy();self.proxy.setSourceModel(self.variant_model)
        self.search.textChanged.connect(self.apply_filter);self.patient_filter.currentTextChanged.connect(self.apply_filter)
        self.variant_table=table(self.proxy,SpreadsheetView)
        self.variant_table.setItemDelegateForColumn(0, SelectionDelegate(self.variant_table))
        self.selection_header=SelectionHeader(self.variant_table)
        self.variant_table.setHorizontalHeader(self.selection_header)
        self.selection_header.checkbox.clicked.connect(self.select_visible)
        self.variant_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        self.variant_table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.variant_table.setToolTip('Select cells and press Ctrl+C to copy to Excel. Tick rows to include them in searches and reports.')
        self.variant_table.setShowGrid(True);self.variant_table.verticalHeader().show()
        self.variant_table.setWordWrap(False)
        self.add_variant_btn=QPushButton('Ny variant…')
        manual_menu=QMenu(self.add_variant_btn)
        manual_menu.addAction('Tom variant…',lambda:self.add_manual_row())
        self.derive_variant_btn=manual_menu.addAction('Fra markert rad…',lambda:self.add_manual_row(from_selected=True))
        self.add_variant_btn.setMenu(manual_menu)
        self.add_variant_btn.setToolTip('Legg til en variant, eller lag én tolkning fra markerte kilderader.')
        self.variant_table.selectionModel().currentRowChanged.connect(self.show_variant)
        split=QSplitter(Qt.Orientation.Vertical);split.addWidget(self.variant_table);self.variant_table.setMinimumHeight(180)
        detail=QWidget();d=QHBoxLayout(detail);d.setContentsMargins(0,0,0,0)
        self.detail=QTextEdit();self.detail.setReadOnly(True);self.detail.setPlaceholderText('Select a variant')
        self.raw_detail=QTextEdit();self.raw_detail.setReadOnly(True)
        tabs=QTabWidget();tabs.addTab(self.detail,'Details')
        tools=QWidget();tool_row=QHBoxLayout(tools);tool_row.setContentsMargins(0,0,0,0)
        self.assessment_btn=self.button('Assess variant',self.assess_variant)
        tool_row.addWidget(self.assessment_btn);tool_row.addWidget(self.button('Source data',self.show_raw_source))
        tabs.setCornerWidget(tools,Qt.Corner.TopRightCorner)
        self.detail.setContextMenuPolicy(Qt.ContextMenuPolicy.DefaultContextMenu)
        d.addWidget(tabs,1)
        self.variant_details=detail
        self.details_toggle=self.button('Variant details',lambda:None);self.details_toggle.setCheckable(True)
        row.addWidget(self.details_toggle)
        self.details_toggle.toggled.connect(detail.setVisible)
        form_box=QWidget();form=QFormLayout(form_box);form.setContentsMargins(18,12,18,12)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.gene_edit=QLineEdit();self.transcript_edit=QLineEdit();self.hgvs_edit=QLineEdit()
        self.genomic_edit=QLineEdit();self.genomic_edit.setPlaceholderText('chr7-123456-A-T')
        self.hgvs_edit.setPlaceholderText('NM_…:c.… or NC_…(NM_…):c.…')
        identity=QWidget();identity_row=QHBoxLayout(identity);identity_row.setContentsMargins(0,0,0,0)
        identity_row.addWidget(QLabel('Gene'));identity_row.addWidget(self.gene_edit,1)
        identity_row.addWidget(QLabel('Source transcript'));identity_row.addWidget(self.transcript_edit,2)
        form.addRow(identity)
        self.normalization_status=QLabel('Run Mutalyzer to check the variant name.');self.normalization_status.setWordWrap(True)
        form.addRow('Mutalyzer',self.normalization_status)
        self.normalization_choices=QComboBox();self.normalization_choices.setAccessibleName('Checked normalization candidates')
        self.normalization_choices.setMinimumContentsLength(18)
        self.normalization_choices.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.use_normalization_btn=self.button('Use checked name',self.use_normalization)
        self.use_normalization_btn.setEnabled(False)
        suggestions=QWidget();suggestion_row=QHBoxLayout(suggestions);suggestion_row.setContentsMargins(0,0,0,0)
        suggestion_row.addWidget(self.normalization_choices,1);suggestion_row.addWidget(self.use_normalization_btn)
        form.addRow('Suggestion',suggestions)
        form.addRow('Reviewed HGVS',self.hgvs_edit)
        form.addRow('Reviewed hg19 REF/ALT',self.genomic_edit)
        self.verified_check=QCheckBox('HGVS / mapping reviewed')
        form.addRow(self.verified_check)
        form.addRow(self.button('Save review',self.save_identity))
        self.verified_check.setToolTip('Review Mutalyzer suggestions and MANE mapping before approval. Original exported fields remain in Source data.')
        form_scroll=QScrollArea();form_scroll.setWidgetResizable(True);form_scroll.setFrameShape(QFrame.Shape.NoFrame)
        form_scroll.setWidget(form_box);tabs.addTab(form_scroll,'Identity review')
        split.addWidget(detail);detail.setMinimumHeight(160);split.setChildrenCollapsible(False)
        split.setStretchFactor(0,3);split.setStretchFactor(1,2);split.setSizes([460,240]);split.setHandleWidth(3);layout.addWidget(split,1)
        detail.hide()
        self.selection_summary=QLabel();self.selection_summary.hide()

    def build_evidence(self):
        layout=self.page();layout.setSpacing(8)
        self.source_options=QGroupBox('Databaser');options=QVBoxLayout(self.source_options)
        self.source_options.setObjectName('databaseChoices')
        options.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        layout.addWidget(self.source_options)
        self.source_checks={};sources=QGridLayout()
        for index,source in enumerate(SOURCES):
            check=QCheckBox(source);check.setChecked(source in self.config.get('sources',['ClinVar','MTBP','Franklin','Mutalyzer','SpliceAI']))
            if source=='SpliceAI':check.setToolTip('Runs for selected intronic variants within ±100 bp. Predictions use hg19, ±500 bp and masked scores; query and transcript screenshots are included.')
            if source=='BRCA Exchange':check.setToolTip('Runs only for BRCA1 and BRCA2. Exact hg19 alleles or versioned HGVS are checked.')
            sources.addWidget(check,index//4,index%4);self.source_checks[source]=check
        options.addLayout(sources)
        choices=QHBoxLayout()
        self.select_all_sources_btn=self.button('Velg alle',lambda:self.select_sources(True))
        self.clear_sources_btn=self.button('Fjern alle',lambda:self.select_sources(False))
        choices.addWidget(self.select_all_sources_btn);choices.addWidget(self.clear_sources_btn)
        self.sources_summary=QLabel();self.sources_summary.setWordWrap(True);choices.addWidget(self.sources_summary,1)
        options.addLayout(choices)
        top=QHBoxLayout()
        self.tissue_patient=QComboBox();self.tissue_patient.currentTextChanged.connect(self.show_tissue)
        self.tissue=QComboBox();self.tissue.setEditable(True);self.tissue.addItems(['Other','Lung','Breast','Colorectal'])
        self.tissue_patient.hide()
        top.addWidget(QLabel('MTBP tissue'));top.addWidget(self.tissue,1)
        top.addWidget(self.button('Save tissue',self.save_tissue));options.addLayout(top)
        self.tissue.currentTextChanged.connect(self.update_sources_summary)
        row=QHBoxLayout();self.run_btn=self.button('Run searches',self.start_queue,True);row.addWidget(self.run_btn)
        self.run_btn.setText('Søk i valgte databaser')
        self.run_btn.setToolTip('Run new, incomplete or outdated searches. Completed results are preserved unless marked Recheck required.')
        self.pause_btn=self.button('Pause',self.pause_queue);self.pause_btn.setEnabled(False);row.addWidget(self.pause_btn)
        self.stop_btn=self.button('Stop',self.stop_queue);self.stop_btn.setEnabled(False);row.addWidget(self.stop_btn)
        self.retry_btn=self.button('Retry failed',lambda:self.start_queue('failed'));row.addWidget(self.retry_btn)
        rerun_menu=QMenu(self)
        self.rerun_btn=rerun_menu.addAction('Selected results');self.rerun_btn.triggered.connect(self.rerun_selected)
        self.rerun_all_btn=rerun_menu.addAction('All selected variants');self.rerun_all_btn.triggered.connect(lambda:self.start_queue('all'))
        self.rerun_menu_btn=self.button('Rerun…',lambda:None);self.rerun_menu_btn.setMenu(rerun_menu);row.addWidget(self.rerun_menu_btn);row.addStretch()
        self.retry_btn.setToolTip('Retry failed searches in the active analysis. MTBP regenerates its complete selected batch.')
        self.rerun_btn.setToolTip('Rerun highlighted results in the active analysis. MTBP regenerates its complete selected batch.')
        layout.addLayout(row)
        self.progress=QProgressBar();self.progress.setRange(0,1);self.progress.setValue(0);self.progress.setTextVisible(False);layout.addWidget(self.progress)
        self.result_counts=QLabel();layout.addWidget(self.result_counts)
        explanation=QLabel('Review match: Confirm variant identity in the source. Hover over a result for the reason. '
                           'In Excel: Treff må kontrolleres.')
        explanation.setWordWrap(True)
        layout.addWidget(explanation)
        layout.addWidget(self.selection_summary);self.selection_summary.show()
        self.result_filter=QComboBox();self.result_filter.addItems(['All results','Needs attention','Matches','Pending','Review match','No match','Recheck required'])
        self.result_filter.currentIndexChanged.connect(self.refresh_evidence)
        filter_row=QHBoxLayout();filter_row.addWidget(self.result_filter);filter_row.addStretch()
        filter_row.addWidget(self.button('Open source',self.open_selected_source))
        filter_row.addWidget(self.button('View evidence',self.inspect_evidence));layout.addLayout(filter_row)
        self.evidence_model=QStandardItemModel(0,6);self.evidence_model.setHorizontalHeaderLabels(['Patient','Variant','Source','Result','Captured (Oslo)','Summary'])
        self.evidence_table=table(self.evidence_model);self.evidence_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.evidence_table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.evidence_table.doubleClicked.connect(lambda index:self.inspect_evidence());layout.addWidget(self.evidence_table,2)
        for check in self.source_checks.values():check.toggled.connect(self.refresh_evidence);check.toggled.connect(self.update_sources_summary)

    def select_sources(self,checked):
        if self.active:return
        for check in self.source_checks.values():check.setChecked(checked)

    def update_sources_summary(self,*args):
        selected=[source for source,check in self.source_checks.items() if check.isChecked()]
        candidates=sum(v.selected and 'SpliceAI' in review_reasons(v) for v in self.active_session().variants)
        splice=f'SpliceAI: {candidates} candidate'+('s' if candidates!=1 else '') if 'SpliceAI' in selected else 'SpliceAI: off'
        self.sources_summary.setText(f'{len(selected)} sources · MTBP: {self.tissue.currentText()} · {splice}')
        self.sources_summary.setToolTip(', '.join(selected))

    def build_report(self):
        layout=self.page();box=QGroupBox('Export reports');form=QVBoxLayout(box)
        row=QHBoxLayout();self.report_patient=QComboBox();self.report_patient.hide()
        self.report_analysis_label=QLabel('Import an analysis first');self.report_analysis_label.setWordWrap(True);row.addWidget(self.report_analysis_label,1)
        self.report_btn=self.button('Export Excel',self.export,True);row.addWidget(self.report_btn)
        row.addWidget(self.button('Open folder',self.open_report_folder))
        self.report_btn.setToolTip('Export the active analysis using the Archer / VPM workbook layout.')
        self.include_evidence=QCheckBox('Include source screenshots');self.include_evidence.setChecked(True)
        self.include_evidence.setToolTip('Include MTBP and variant source images in the same Excel workbook.')
        form.addWidget(self.include_evidence)
        form.addLayout(row);layout.addWidget(box)
        self.report_log=QPlainTextEdit();self.report_log.setReadOnly(True);layout.addWidget(self.report_log,1)
        self.report_log.setPlaceholderText('Exported files')

    def build_settings(self):
        outer=self.page();scroll=QScrollArea();scroll.setFrameShape(QFrame.Shape.NoFrame);scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content=QWidget();content.setObjectName('settingsContent');content.setMaximumWidth(920)
        layout=QVBoxLayout(content);layout.setContentsMargins(0,0,0,0);layout.setSpacing(16)
        layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        scroll.setWidget(content);outer.addWidget(scroll)
        box=QGroupBox();box.setObjectName('settingsCard');form=QFormLayout(box);form.setVerticalSpacing(14)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        heading=QLabel('Appearance & browser');heading.setObjectName('settingsHeading');form.addRow(heading)
        self.background=QCheckBox('Minimise automated Edge windows');self.background.setChecked(self.config.get('background',True));form.addRow(self.background)
        self.text_size=QComboBox()
        for label,value in [('Compact (14 px)',14),('Standard (16 px)',16),('Large (18 px)',18),('Extra large (20 px)',20)]:self.text_size.addItem(label,value)
        self.text_size.setCurrentIndex(self.text_size.findData(text_pixels(self.config.get('text_size',16))))
        self.text_size.currentIndexChanged.connect(self.apply_appearance)
        form.addRow('Text size',self.text_size)
        self.igv_distance=QSpinBox();self.igv_distance.setRange(0,1000000);self.igv_distance.setSuffix(' bp')
        self.igv_distance.setValue(self.config.get('igv_distance_bp',IGV_DISTANCE_BP))
        self.igv_distance.setToolTip('Maksimal avstand mellom valgte varianter i samme gen for IGV-varsel. Standard: 10 bp.')
        self.igv_distance.valueChanged.connect(self.update_igv_distance)
        form.addRow('IGV: avstand mellom varianter',self.igv_distance)
        settings_actions=QWidget();settings_row=QHBoxLayout(settings_actions);settings_row.setContentsMargins(0,0,0,0)
        settings_row.addWidget(self.button('Save settings',self.save_settings));settings_row.addStretch()
        form.addRow(settings_actions)
        layout.addWidget(box)
        self.tissue.setToolTip('Choose an exact portal option. Default: Other.')
        account_box=QGroupBox();account_box.setObjectName('settingsCard');account_form=QFormLayout(account_box);account_form.setVerticalSpacing(14)
        account_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        account_form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        heading=QLabel('Innlogging');heading.setObjectName('settingsHeading');account_form.addRow(heading)
        self.login_summary=QLabel();self.login_summary.setWordWrap(True);account_form.addRow(self.login_summary)
        self.login_source=QComboBox();self.login_source.addItems(ACCOUNT_PROVIDERS)
        self.account_username=QLineEdit();self.account_password=QLineEdit()
        self.account_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.account_password.setPlaceholderText('Passord')
        account_form.addRow('Tjeneste',self.login_source);account_form.addRow('Brukernavn / e-post',self.account_username)
        account_form.addRow('Passord',self.account_password)
        self.account_status=QLabel();self.account_status.setWordWrap(True);account_form.addRow(self.account_status)
        actions=QWidget();actions_row=QHBoxLayout(actions);actions_row.setContentsMargins(0,0,0,0)
        self.login_btn=self.button('Logg inn / kontroller',self.login,True);self.account_save_btn=self.login_btn;actions_row.addWidget(self.login_btn)
        self.login_cancel_btn=self.button('Avbryt',self.cancel_login);self.login_cancel_btn.setEnabled(False);actions_row.addWidget(self.login_cancel_btn)
        self.account_clear_btn=self.button('Glem passord',self.forget_password);actions_row.addWidget(self.account_clear_btn)
        actions_row.addStretch()
        account_form.addRow(actions);layout.addWidget(account_box)
        self.login_source.currentTextChanged.connect(self.show_account);self.show_account()
        self.account_password.setToolTip('Lagres i Windows Legitimasjonsbehandling etter bekreftet innlogging.')
        layout.addStretch()

    def open_imported_sample(self,index):
        id=self.import_model.item(index.row(),0).data(Qt.ItemDataRole.UserRole)
        self.analysis_selector.setCurrentIndex(self.analysis_selector.findData(id));self.nav.setCurrentRow(1)

    def navigate(self,index):
        if index!=3 and isinstance(self.active,LoginWorker):self.cancel_login()
        self.pages.setCurrentIndex(index);self.title.setText(self.nav.item(index).text())
        self.analysis_context.setVisible(index in (1,2));self.analysis_edit_btn.setVisible(index in (1,2))
        self.summary.setVisible(index!=3)
        self.refresh_counts()

    def apply_appearance(self,*args):
        pixels=text_pixels(self.text_size.currentData())
        font=QFont('Segoe UI');font.setPixelSize(pixels);self.setFont(font)
        self.setPalette(light_palette())
        self.setStyleSheet(STYLE.replace('font-size: 16px',f'font-size: {pixels}px'))
        for combo in self.findChildren(QComboBox):combo.view().setPalette(light_palette())
        for view in (self.variant_table,self.qc_table,self.evidence_table):
            view.verticalHeader().setDefaultSectionSize(max(40,pixels+24))
        self.progress.setMinimumHeight(max(32,pixels+16))
        self.nav.setFixedHeight(sum(self.nav.sizeHintForRow(i) for i in range(self.nav.count()))+10)
        for i in range(self.sample_list.count()):self.sample_list.item(i).setSizeHint(QSize(0,max(76,pixels*3+24)))
        self.fit_table_headers()

    def fit_table_headers(self):
        # Keep header labels and sorting arrows readable at every text size.
        for view in (self.variant_table,self.qc_table,self.evidence_table):
            header=view.horizontalHeader();model=view.model()
            for column in range(model.columnCount()):
                label=str(model.headerData(column,Qt.Orientation.Horizontal) or '')
                minimum=header.fontMetrics().horizontalAdvance(label)+40
                if view.columnWidth(column)<minimum:view.setColumnWidth(column,minimum)

    def notify_error(self,message):
        self.record_activity('Error: '+message)
        if isinstance(self.active,EvidenceWorker):self.run_state='Failed';self.update_run_status()
        if isinstance(self.active,LoginWorker):self.set_login_state(self.active.source,False)
        self.banner.setText(message);QMessageBox.warning(self,'Solide',message)

    def busy(self,value):
        for widget in (self.import_btn,self.clear_btn,self.run_btn,self.login_btn,self.report_btn,
                       self.assessment_btn,self.variant_table,self.gene_edit,self.transcript_edit,self.hgvs_edit,self.genomic_edit,
                       self.verified_check,self.background,self.tissue,self.select_rows_btn,self.clear_selection_btn,
                       self.add_variant_btn,self.derive_variant_btn,
                       self.retry_btn,self.rerun_btn,self.rerun_all_btn,self.rerun_menu_btn,self.account_save_btn,self.account_clear_btn,
                       self.account_username,self.account_password,self.login_source,
                       self.analysis_selector,self.analysis_edit_btn,self.include_evidence,self.sample_list,self.next_btn,self.show_all_rows,self.source_options):
            widget.setEnabled(not value)
        self.normalization_choices.setEnabled(not value)
        self.use_normalization_btn.setEnabled(not value and self.normalization_choices.count()>0)
        self.next_btn.setEnabled(not value and any(v.selected for v in self.active_session().variants))
        self.login_cancel_btn.setEnabled(value and isinstance(self.active,LoginWorker))
        self.refresh_counts()

    def launch(self,worker):
        self.active=worker;self.workers.append(worker);self.busy(True)
        worker.error.connect(self.notify_error)
        worker.finished.connect(lambda:self.finished(worker))
        worker.start()

    def finished(self,worker):
        if isinstance(worker,LoginWorker):worker.password=''
        if isinstance(worker,EvidenceWorker):
            self.run_timer.stop();self.update_run_status()
            self.session.history.append({'event':'run_end','run_id':self.run_id,'state':self.run_state,
                'analysis_id':self.active_analysis_id,
                'completed':len(self.run_done),'total':len(self.run_plan),'time':oslo_now().isoformat()})
            self.dirty=True
        else:
            self.live_status.setText('Idle')
        if self.active is worker:self.active=None;self.busy(False)
        self.workers.remove(worker);worker.deleteLater()
        self.pause_btn.setEnabled(False);self.stop_btn.setEnabled(False)
        self.refresh_evidence()
        if self.close_after_login and isinstance(worker,LoginWorker):QTimer.singleShot(0,self.close)

    def import_files(self):
        paths,_=QFileDialog.getOpenFileNames(self,'Open TSV files','','TSV files (*.tsv)')
        if not paths:return
        def read():
            results=[]
            for path in paths:
                try:results.append((path,load_file(Path(path)),''))
                except Exception as exc:results.append((path,None,str(exc)))
            return results
        worker=Worker(read);worker.result.connect(self.accept_import);self.launch(worker)
        self.banner.setText('Reading files…')

    def accept_import(self,results):
        imported=failed=skipped=rows_added=0
        for path,result,error in results:
            if error:
                failed+=1
                message=f'Import failed: {error}'
                self.import_log.appendPlainText(message);self.record_activity(message)
                continue
            patient=normalize_oum(result.sample_hint)
            assembly=result.assembly if result.assembly!='Unknown' else 'GRCh37'
            profile,assay=result.profile,result.assay
            needs_confirmation=(not valid_oum(patient) or len(result.sample_candidates)!=1 or profile=='Unassigned'
                                or any('Confirm sample identity' in warning for warning in result.warnings))
            if needs_confirmation:
                dialog=SampleImportDialog(result,Path(path),self)
                if dialog.exec()!=QDialog.DialogCode.Accepted:skipped+=1;continue
                patient=normalize_oum(dialog.patient.text());assembly=dialog.assembly.currentText()
                profile=dialog.profile.currentText();assay=dialog.assay.text().strip() or 'Unknown'
            if not valid_oum(patient):
                failed+=1;self.notify_error('Skriv et gyldig OUM-nummer, f.eks. 26OUM12345.');continue
            before=len(self.session.variants)
            try:
                analysis=add_analysis(self.session,result,patient,assembly,profile,assay)
            except ValueError as exc:
                failed+=1;self.notify_error(str(exc));self.record_activity(f'Import failed: {exc}');continue
            self.active_analysis_id=analysis.id
            new_variants=self.session.variants[before:]
            added=len(source_row_groups(new_variants))
            # A source PRESENT call is not the user's choice for database searches.
            # Reimporting the same file retains the choices already made.
            for variant in new_variants:variant.selected=False
            imported+=1;rows_added+=added
            self.session.history.append({'event':'import','time':oslo_now().isoformat(),
                                         'file':path,'rows':added,'patient':patient,'analysis_id':analysis.id,
                                         'detected_profile':result.profile,'confirmed_profile':profile,
                                         'detection_reason':result.detection_reason,'sample_candidates':result.sample_candidates})
            alternatives=f' · {len(new_variants)} valgbare annotasjoner' if len(new_variants)>added else ''
            self.import_log.appendPlainText(f'{added} rows imported; {len(result.variants)-added} duplicates skipped.{alternatives}\n'+'\n'.join(result.warnings))
            self.record_activity(f'Imported {added} rows; {len(result.variants)-added} duplicates skipped')
            for warning in result.warnings:self.record_activity(warning)
        if imported:self.search.clear();self.dirty=True;self.refresh();self.nav.setCurrentRow(1)
        if imported:
            message=f'Imported {rows_added:,} rows from {imported} files'
            if failed:message+=f' · {failed} failed (see Log)'
            if skipped:message+=f' · {skipped} skipped'
        elif failed:message=f'Import failed for {failed} files. Open Log for details.'
        else:message='Import cancelled'
        self.banner.setText(message)

    def refresh(self):
        ensure_analyses(self.session)
        self.analysis_selector.blockSignals(True);self.analysis_selector.clear()
        for analysis in self.session.analyses:self.analysis_selector.addItem(self.analysis_label(analysis),analysis.id)
        index=self.analysis_selector.findData(self.active_analysis_id)
        if index<0:index=0 if self.session.analyses else -1
        self.analysis_selector.setCurrentIndex(index);self.active_analysis_id=self.analysis_selector.currentData()
        self.analysis_selector.blockSignals(False)
        self.refresh_samples()
        self.import_model.removeRows(0,self.import_model.rowCount())
        for analysis in self.session.analyses:
            values=[analysis.patient,analysis.profile,Path(analysis.source_file).name,len(source_row_groups(self.session.analysis_variants(analysis.id)))]
            items=[QStandardItem(str(value)) for value in values]
            items[0].setData(analysis.id,Qt.ItemDataRole.UserRole)
            for item in items:item.setToolTip(self.analysis_label(analysis)+'\n'+analysis.source_file)
            self.import_model.appendRow(items)
        for column,width in enumerate([155,140,380,75]):self.import_table.setColumnWidth(column,width)
        active=self.session.analysis(self.active_analysis_id) if self.active_analysis_id else None
        self.analysis_context.setText(f'{active.patient} · {active.profile}'+(f' · {active.assay}' if active.assay not in {'Unknown',active.profile} else '') if active else 'Open a TSV to start.')
        self.analysis_context.setToolTip(active.source_file if active else '')
        self.analysis_edit_btn.setEnabled(active is not None and not self.active)
        self.empty_state.setVisible(active is None);self.workspace_pages.setVisible(active is not None)
        scope=self.active_session()
        self.variant_model.set_variants(scope.variants)
        self.show_variant(self.proxy.index(-1,0))
        self.qc_model.removeRows(0,self.qc_model.rowCount())
        failed=set();count=0
        for v in scope.variants:
            for flag in qc_flags(v):
                items=[QStandardItem(str(x)) for x in [v.patient,v.gene,flag.category,flag.status,flag.message,v.kind,v.source_row]]
                self.qc_model.appendRow(items);count+=1
                if flag.category=='Coverage' and flag.status=='Failed':failed.add(v.id)
        failed_rows=len(source_row_groups([v for v in scope.variants if v.id in failed]))
        self.qc_summary.setText(f'{count} quality flags · {failed_rows} exported rows with coverage <500')
        for combo,first in [(self.patient_filter,'All patients'),(self.tissue_patient,None),(self.report_patient,'All patients')]:
            prior=combo.currentText();combo.blockSignals(True);combo.clear()
            if first:combo.addItem(first)
            combo.addItems(scope.patients)
            if combo.findText(prior)>=0:combo.setCurrentText(prior)
            combo.blockSignals(False)
        self.show_tissue();self.update_sources_summary();self.apply_filter();self.refresh_counts();self.refresh_evidence()
        self.report_analysis_label.setText(self.analysis_label(self.session.analysis(self.active_analysis_id)) if self.active_analysis_id else 'Import an analysis first')
        self.variant_table.setColumnHidden(1,True)
        self.variant_table.setColumnWidth(0,88);self.variant_table.setColumnWidth(1,145);self.variant_table.setColumnWidth(2,95)
        self.variant_table.setColumnWidth(3,150);self.variant_table.setColumnWidth(4,200)
        self.qc_table.setColumnWidth(4,430)
        self.fit_table_headers()

    def refresh_counts(self):
        variants=self.active_session().variants
        total=len(variants);selected=sum(v.selected for v in variants)
        visible=self.proxy.rowCount()
        self.next_btn.setEnabled(bool(selected) and not self.active)
        if self.nav.currentRow()==0:self.summary.setText(f'{len(self.session.analyses)} files · {len(source_row_groups(self.session.variants)):,} rows')
        else:self.summary.setText(f'{total:,} rows · {selected} selected'+(f' · {visible} shown' if visible<total else ''))
        distance=self.variant_model.distance
        self.selection_summary.setText(f'{selected} varianter valgt · Oransje: sjekk IGV (≤{distance} bp)')
        self.selection_summary.setToolTip(f'Lilla: overlappende annotasjoner. Oransje: valgte, ulike varianter i samme gen innen {distance} bp – vurder cis/trans i IGV.')
        visible_rows=[self.variant_model.variants[self.proxy.mapToSource(self.proxy.index(row,0)).row()]
                      for row in range(self.proxy.rowCount())]
        count=sum(v.selected for v in visible_rows)
        check=self.selection_header.checkbox
        check.setCheckState(Qt.CheckState.Checked if visible_rows and count==len(visible_rows) else
                            Qt.CheckState.PartiallyChecked if count else Qt.CheckState.Unchecked)
        check.setEnabled(bool(visible_rows) and not self.active)
        self.add_variant_btn.setEnabled(bool(self.active_analysis_id) and not self.active)
        self.derive_variant_btn.setEnabled(bool(visible_rows) and not self.active)

    def apply_filter(self,*args):
        self.proxy.candidates_only=not self.show_all_rows.isChecked()
        self.proxy.set_filters(self.patient_filter.currentText(),self.search.text().strip())
        self.refresh_counts()

    def searchable(self,v):
        return ' '.join(str(x) for x in (v.patient,v.gene,v.transcript,v.coding,v.protein,v.kind,v.call,v.locus)).casefold()

    def select_visible(self,value):
        if self.active:return
        rows=[self.proxy.mapToSource(self.proxy.index(row,0)).row() for row in range(self.proxy.rowCount())]
        for row in rows:self.variant_model.variants[row].selected=bool(value)
        if self.variant_model.variants:
            self.variant_model.dataChanged.emit(self.variant_model.index(0,0),self.variant_model.index(len(self.variant_model.variants)-1,0))
        self.mark_dirty()

    def add_manual_row(self,from_selected=False):
        if self.active or not self.active_analysis_id:return
        indexes=self.variant_table.selectionModel().selectedIndexes() if from_selected else []
        rows=sorted({self.proxy.mapToSource(index).row() for index in indexes})
        if from_selected and not rows:
            self.banner.setText('Marker én eller flere kilderader først.');return
        parents=[self.variant_model.variants[row] for row in rows]
        initial={}
        if len(parents)==1:
            coding,protein,transcript=display_identity(parents[0])
            initial={'gene':parents[0].gene if ',' not in parents[0].gene else '',
                     'transcript':transcript if ',' not in transcript else '',
                     'coding':coding.split(':')[-1] if ',' not in coding else '',
                     'protein':protein if ',' not in protein else ''}
        elif parents:
            for field in ('gene','transcript'):
                values={getattr(parent,field) for parent in parents}
                if len(values)==1 and ',' not in next(iter(values)):initial[field]=values.pop()
        dialog=ManualVariantDialog(self,initial=initial,from_selected=from_selected)
        if dialog.exec()!=QDialog.DialogCode.Accepted:return
        try:
            variant=add_manual_variant(self.session,self.active_analysis_id,**dialog.values(),
                                       parent_ids=[parent.id for parent in parents])
        except ValueError as exc:self.notify_error(str(exc));return
        self.search.clear();self.mark_dirty();self.refresh()
        row=next(index for index,item in enumerate(self.variant_model.variants) if item.id==variant.id)
        index=self.proxy.mapFromSource(self.variant_model.index(row,2))
        self.variant_table.setCurrentIndex(index);self.variant_table.scrollTo(index)
        self.banner.setText('Manuell variant lagt til. Gen, transkript og genomisk endring kontrolleres ved søk.')

    def select_highlighted(self):
        if self.active:return
        selected={self.proxy.mapToSource(index).row() for index in self.variant_table.selectionModel().selectedIndexes()}
        if not selected:
            self.banner.setText('Marker radene du vil bruke, eller kryss av i Valgt-kolonnen.');return
        for row,variant in enumerate(self.variant_model.variants):variant.selected=row in selected
        self.variant_model.dataChanged.emit(self.variant_model.index(0,0),self.variant_model.index(len(self.variant_model.variants)-1,0))
        self.mark_dirty()

    def clear_selection(self):
        if self.active:return
        for variant in self.variant_model.variants:variant.selected=False
        if self.variant_model.variants:
            self.variant_model.dataChanged.emit(self.variant_model.index(0,0),self.variant_model.index(len(self.variant_model.variants)-1,0))
        self.mark_dirty()

    def mark_dirty(self):
        self.variant_model.refresh_proximity()
        self.dirty=True;self.refresh_counts();self.refresh_evidence();self.update_sources_summary()

    def show_variant(self,index,*args):
        if not index.isValid():
            self.current_variant=None;self.detail.clear();self.raw_detail.clear()
            self.normalization_choices.clear();self.use_normalization_btn.setEnabled(False)
            self.normalization_status.setText('Select a variant to review its name.')
            for edit in (self.gene_edit,self.transcript_edit,self.hgvs_edit,self.genomic_edit):edit.clear()
            self.verified_check.setChecked(False);return
        source=self.proxy.mapToSource(index);v=self.variant_model.variants[source.row()];self.current_variant=v
        self.gene_edit.setText(v.gene);self.transcript_edit.setText(v.transcript)
        self.hgvs_edit.setText(v.corrected_hgvs);self.verified_check.setChecked(v.nomenclature_verified)
        self.genomic_edit.setText(v.controlled_genomic)
        self.show_normalization(v)
        coding,protein,transcript=display_identity(v)
        original=[f'Opprinnelig: {v.transcript}:{v.coding} {v.protein}'] if v.corrected_hgvs else []
        lines=[f'{v.gene}  {protein}',f'DNA: {coding}',f'Transcript: {transcript or "Missing"}',*original,
               f'Assembly: {v.assembly}   Locus: {v.locus or "Missing"}',
               f'Allele frequency: {v.af_percent if v.af_percent is not None else "Missing"} %   Coverage: {v.coverage if v.coverage is not None else "Missing"}',
               f'Source: {Path(v.source_file).name} · row {v.source_row}',
               '\nReview needed: '+(', '.join(review_reasons(v)) or 'No additional identity checks'),
               *[f'{f.category}: {f.status} – {f.message}' for f in qc_flags(v)],
               f'\nClassification: {v.classification or "Pending"} · Report: {v.report_decision}',
               f'Reviewer: {v.reviewer or "—"}', '\nAssessment: '+v.comment]
        opa_reference=v.raw.get('_opa_reference',{})
        if isinstance(opa_reference,dict) and opa_reference.get('transcript')==transcript:
            lines.insert(3,'OPA-referanse: '+str(opa_reference.get('source','laboratoriets NM-liste')))
        if v.id in self.variant_model.nearby:
            lines.insert(0,igv_message(v,self.variant_model.nearby[v.id]))
        for source,e in v.evidence.items():
            state=STATUS.get(e.get('status'),e.get('status','Unknown')) if evidence_is_current(v,e,self.session.tissue_for(v),self.session) else 'Outdated'
            if legacy_franklin_classification(e):
                state=assess_evidence(v,e,self.session).label
            lines.append(f'\n{source}: {state}\n{evidence_summary_text(e)}')
        self.detail.setPlainText('\n'.join(lines))
        self.raw_detail.setPlainText(json.dumps({'source':v.source_file,'row':v.source_row,'assembly':v.assembly,
            'review_needed':review_reasons(v),'raw_data':v.raw,'evidence':v.evidence},ensure_ascii=False,indent=2,default=str))

    def show_normalization(self,v):
        self.normalization_choices.clear();self.use_normalization_btn.setEnabled(False)
        evidence=v.evidence.get('Mutalyzer',{})
        if not evidence:
            self.normalization_status.setText('Run Mutalyzer to check the variant name.');return
        if not evidence_is_current(v,evidence,self.session.tissue_for(v),self.session):
            self.normalization_status.setText('Outdated — rerun Mutalyzer for the current identity.');return
        assessment=evidence.get('raw',{}).get('nomenclature_assessment',{})
        applied=evidence.get('raw',{}).get('nomenclature_application',{}).get('applied') is True
        unchanged=assessment.get('status')=='Unchanged' and assessment.get('identity_confirmed') is True
        self.normalization_status.setText('Normalisert · brukes i søk og rapport' if applied else
            'Navnet er kontrollert · uendret' if unchanged else
            assessment.get('status','Review required')+' · '+assessment.get('reason',evidence.get('summary','')))
        if not assessment.get('identity_confirmed') or assessment.get('status')=='Conflict':return
        candidates=assessment.get('candidates',[])
        for candidate in candidates:
            description=candidate.get('description','')
            if description:self.normalization_choices.addItem(description,description)
        preferred=self.normalization_choices.findData(assessment.get('suggested_hgvs'))
        if preferred>=0:self.normalization_choices.setCurrentIndex(preferred)
        self.use_normalization_btn.setEnabled(self.normalization_choices.count()>0 and not self.active)

    def use_normalization(self):
        if self.active or not self.current_variant:return
        v=self.current_variant;evidence=v.evidence.get('Mutalyzer',{})
        if not evidence_is_current(v,evidence,self.session.tissue_for(v),self.session):return
        assessment=evidence.get('raw',{}).get('nomenclature_assessment',{})
        choice=self.normalization_choices.currentData()
        if not assessment.get('identity_confirmed') or assessment.get('status')=='Conflict' or not choice:return
        if choice not in {candidate.get('description') for candidate in assessment.get('candidates',[])}:return
        self.hgvs_edit.setText(choice);self.genomic_edit.setText(assessment.get('source_genomic_query',''))
        self.verified_check.setChecked(False)
        self.banner.setText('Checked name copied. Review the HGVS and alleles, then approve and save.')

    def refresh_variant_row(self,variant):
        # Values changed; row layout did not. A bare layoutChanged notification
        # can leave Qt proxy indexes invalid during selection/detail updates.
        row=next((i for i,v in enumerate(self.variant_model.variants) if v is variant),None)
        if row is not None:
            self.variant_model.dataChanged.emit(self.variant_model.index(row,0),
                self.variant_model.index(row,self.variant_model.columnCount()-1))

    def assess_variant(self):
        if self.active or not self.current_variant:return
        dialog=AssessmentDialog(self.current_variant,self)
        if dialog.exec()!=QDialog.DialogCode.Accepted:return
        save_assessment(self.session,self.current_variant,**dialog.values())
        self.refresh_variant_row(self.current_variant)
        self.mark_dirty();self.show_variant(self.variant_table.currentIndex())
        self.banner.setText('Assessment saved.')

    def save_identity(self):
        if self.active:return
        v=self.current_variant
        if not v:return
        hgvs=self.hgvs_edit.text().strip()
        genomic=self.genomic_edit.text().strip()
        if genomic and not re.fullmatch(r'(?:chr)?(?:[1-9]|1\d|2[0-2]|X|Y|M)-[1-9]\d*-[ACGT]+-[ACGT]+',genomic,re.I):
            self.notify_error('Use chr-pos-REF-ALT on hg19.');return
        if self.verified_check.isChecked() and not re.fullmatch(r'(?:NM_|NR_|NC_|NG_)[\w.]+(?:\((?:NM_|NR_)[\w.]+\))?:[cgnm]\..+',hgvs):
            self.notify_error('Enter full HGVS with a reference before approving.');return
        v.gene=self.gene_edit.text().strip();v.transcript=self.transcript_edit.text().strip()
        v.corrected_hgvs=hgvs;v.nomenclature_verified=self.verified_check.isChecked()
        v.controlled_genomic=genomic
        self.session.history.append({'event':'identity_review','id':v.id,'time':oslo_now().isoformat(),'hgvs':hgvs})
        self.mark_dirty();self.refresh_variant_row(v);self.refresh_evidence()
        self.show_normalization(v)
        self.banner.setText('Review saved. Previous evidence may be outdated.')

    def show_tissue(self,*args):
        if not self.active_analysis_id:return
        analysis=self.session.analysis(self.active_analysis_id)
        self.tissue.setCurrentText(self.session.tissues.get(analysis.id,self.session.tissue(analysis.patient)))

    def save_tissue(self):
        if self.active:return
        if not self.active_analysis_id:return
        self.session.tissues[self.active_analysis_id]=self.tissue.currentText().strip() or 'Other'
        self.mark_dirty();self.refresh_evidence()
        self.banner.setText('Tissue saved. Rerun searches if the tissue changed.')

    def refresh_evidence(self):
        selected_keys=set()
        if hasattr(self,'evidence_table'):
            for index in self.evidence_table.selectionModel().selectedRows():
                item=self.evidence_model.item(index.row(),0)
                if item:selected_keys.add(tuple(item.data(Qt.ItemDataRole.UserRole+1) or ()))
        self.evidence_model.removeRows(0,self.evidence_model.rowCount())
        counts={'Verified match':0,'Review match':0,'Pending':0,'attention':0}
        scope=self.active_session()
        for v in scope.variants:
            sources=set(v.evidence)
            if v.selected:sources.update(s for s,c in self.source_checks.items() if c.isChecked())
            for source in SOURCES:
                if source not in sources:continue
                if not source_applies(v,source):continue
                e=v.evidence.get(source,{})
                assessment=assess_evidence(v,e,scope)
                state=assessment.label
                if state in counts:counts[state]+=1
                attention=assessment.retryable or state in {'Review required','Review match'}
                if attention:counts['attention']+=1
                mode=self.result_filter.currentText()
                if mode=='Needs attention' and not attention:continue
                if mode=='Matches' and state not in {'Verified match','Review match'}:continue
                if mode in {'Pending','Review match','No match','Recheck required'} and state!=mode:continue
                variant=f'{v.gene} {v.corrected_hgvs or v.coding or v.protein}'.strip()
                row=[QStandardItem(str(x)) for x in [v.patient,variant,source,state,
                    oslo_text(e.get('captured_at','')),evidence_summary_text(e) or assessment.reason]]
                attempts=cosmic_attempt_summary(e) if source=='COSMIC' else ''
                tooltip='\n'.join(filter(None,[assessment.reason,attempts]))
                for item in row:item.setToolTip(tooltip)
                if state=='Recheck required':row[5].setText(assessment.reason)
                if state=='Review match':
                    row[3].setBackground(QColor('#FFF1CA'))
                    row[3].setForeground(QColor('#604000'))
                row[0].setData(e.get('url',''),Qt.ItemDataRole.UserRole)
                row[0].setData((v.id,source),Qt.ItemDataRole.UserRole+1)
                self.evidence_model.appendRow(row)
        for i,width in enumerate((125,230,100,145,235,400)):self.evidence_table.setColumnWidth(i,width)
        self.fit_table_headers()
        self.result_counts.setText(f"{counts['Verified match']} verified · {counts['Review match']} to review · {counts['attention']} need attention · {counts['Pending']} pending")
        selection=self.evidence_table.selectionModel()
        from PyQt6.QtCore import QItemSelectionModel
        for row in range(self.evidence_model.rowCount()):
            item=self.evidence_model.item(row,0)
            if tuple(item.data(Qt.ItemDataRole.UserRole+1)) in selected_keys:
                selection.select(self.evidence_model.index(row,0),QItemSelectionModel.SelectionFlag.Select|QItemSelectionModel.SelectionFlag.Rows)

    def open_evidence_url(self,index):
        url=self.evidence_model.item(index.row(),0).data(Qt.ItemDataRole.UserRole)
        if url and url.startswith(('https://','http://')):QDesktopServices.openUrl(QUrl(url))

    def selected_result_keys(self):
        return {tuple(self.evidence_model.item(i.row(),0).data(Qt.ItemDataRole.UserRole+1))
            for i in self.evidence_table.selectionModel().selectedRows()}

    def open_selected_source(self):
        rows=self.evidence_table.selectionModel().selectedRows()
        if rows:self.open_evidence_url(rows[0])

    def show_raw_source(self):
        dialog=QDialog(self);dialog.setWindowTitle('Source data');dialog.resize(850,650)
        layout=QVBoxLayout(dialog);text=QPlainTextEdit();text.setReadOnly(True)
        text.setPlainText(self.raw_detail.toPlainText());layout.addWidget(text)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Close);buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons);dialog.exec()

    def inspect_evidence(self):
        keys=self.selected_result_keys()
        if not keys:return
        id,source=next(iter(keys));v=next((v for v in self.session.variants if v.id==id),None)
        if not v:return
        e=v.evidence.get(source,{})
        assessment=assess_evidence(v,e,self.session)
        dialog=QDialog(self);dialog.setWindowTitle(f'{source} · {v.gene}');dialog.resize(1000,760)
        layout=QVBoxLayout(dialog);layout.addWidget(QLabel(f'{assessment.label} · {assessment.reason}'))
        text=QPlainTextEdit();text.setReadOnly(True)
        text.setPlainText(json.dumps(e,ensure_ascii=False,indent=2,default=str));text.setMaximumHeight(170)
        layout.addWidget(text)
        from PyQt6.QtWidgets import QScrollArea
        from PyQt6.QtGui import QPixmap
        scroll=QScrollArea();scroll.setWidgetResizable(True);images=QWidget();images_layout=QVBoxLayout(images)
        raw=e.get('raw',{});captures=raw.get('screenshots',[]) or ([{'path':raw['screenshot']}] if raw.get('screenshot') else [])
        if raw.get('patient_report_screenshot'):captures=[*captures,{'path':raw['patient_report_screenshot'],'label':'Full MTBP report'}]
        for capture in captures:
            path=Path(capture.get('path',''));images_layout.addWidget(QLabel(capture.get('label','Screenshot')))
            image=QLabel();pixmap=QPixmap(str(path)) if path.is_file() else QPixmap()
            if pixmap.isNull():image.setText('Screenshot unavailable')
            else:image.setPixmap(pixmap.scaledToWidth(min(920,pixmap.width()),Qt.TransformationMode.SmoothTransformation))
            images_layout.addWidget(image)
        if not captures:images_layout.addWidget(QLabel('No screenshots captured'))
        images_layout.addStretch();scroll.setWidget(images);layout.addWidget(scroll,1)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Close);buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons);dialog.exec()

    def record_activity(self,message):
        entry=self.activity.write(message) if self.activity else f'{oslo_now():%H:%M:%S}  {message}'
        if hasattr(self,'queue_log'):self.queue_log.appendPlainText(entry)

    def show_account(self,*args):
        source=self.login_source.currentText();username=self.config.get('accounts',{}).get(source,'')
        self.account_username.setText(username);self.account_password.clear()
        try:
            password=read_password(source,username)
            if password and self.activity:self.activity.secrets.add(password)
            stored='Passord lagret' if password else 'Ingen lagret passord'
        except Exception:stored='Logg inn i Edge'
        checked=self.config.get('login_checks',{}).get(source,{})
        current=source in self.login_verified
        state='Innlogget' if current else ('Logg inn' if checked.get('state')=='Sign-in not confirmed' else 'Ikke kontrollert')
        previous=('Sist bekreftet' if checked.get('state')=='Last sign-in confirmed' else 'Sist kontrollert')
        stamp=(' · '+(previous+' ' if not current else '')+oslo_text(checked['time'])) if checked.get('time') else ''
        self.account_status.setText(state+stamp+'\n'+stored)
        self.account_status.setStyleSheet('color: #24613B; font-weight: 600;' if current else 'color: #596454;')
        self.refresh_login_indicators()

    def refresh_login_indicators(self):
        all_confirmed=all(source in self.login_verified for source in ACCOUNT_PROVIDERS)
        if hasattr(self,'login_summary'):
            count=len(self.login_verified)
            self.login_summary.setText('Innlogget på alle' if all_confirmed else f'{count} av {len(ACCOUNT_PROVIDERS)} innlogginger bekreftet')
            self.login_summary.setStyleSheet('color: #24613B; font-weight: 600;' if all_confirmed else 'color: #596454;')
        for source in ACCOUNT_PROVIDERS:
            check=self.source_checks.get(source)
            if check is None:continue
            confirmed=source in self.login_verified
            check.setText(source+(' · Innlogget' if confirmed else ' · Logg inn'))
            check.setStyleSheet('color: #24613B;' if confirmed else '')
            check.setToolTip(('Innlogget · ' if confirmed else 'Innlogging kreves · ')+source)

    def set_login_state(self,source,confirmed):
        if source not in ACCOUNT_PROVIDERS:return
        if confirmed:self.login_verified.add(source)
        else:self.login_verified.discard(source)
        self.config.setdefault('login_checks',{})[source]={'state':'Last sign-in confirmed' if confirmed else 'Sign-in not confirmed',
            'time':oslo_now().isoformat()}
        try:atomic_write(self.config_path,json.dumps(self.config,ensure_ascii=False,indent=2))
        except Exception as exc:self.record_activity('Kunne ikke lagre innloggingsstatus: '+str(exc))
        self.show_account()

    def save_account(self):
        self.login()

    def forget_password(self):
        if self.active:return
        source=self.login_source.currentText();username=self.config.get('accounts',{}).get(source,'')
        try:remove_password(source,username);self.set_login_state(source,False);self.record_activity(f'{source}: passord fjernet')
        except Exception as exc:self.notify_error(str(exc))

    def clear_files(self):
        if self.active:return
        self.session=Session();self.session_path=None;self.active_analysis_id=None
        self.current_variant=None;self.dirty=False;self.search.clear()
        self.run_plan=set();self.run_done=set();self.run_state='Idle'
        self.run_history_saved=set();self.run_id=None
        if self.activity:self.activity.close()
        self.temporary_workspace.cleanup()
        self.temporary_workspace=tempfile.TemporaryDirectory(prefix='solide-')
        try:self.activity=ActivityLog(Path(self.temporary_workspace.name)/'activity.log')
        except OSError:self.activity=None
        self.queue_log.clear();self.import_log.clear();self.report_log.clear()
        self.progress.setRange(0,1);self.progress.setValue(0);self.refresh();self.update_run_status()
        self.banner.setText('Files cleared. Open a TSV to start again.')

    def load_session_path(self,path):
        session=load_session(Path(path))
        self.session=session;self.session_path=Path(path);self.dirty=False;self.active_analysis_id=None
        self.refresh();self.record_activity('Session opened');self.banner.setText('Session opened')

    def update_igv_distance(self,value):
        self.variant_model.distance=value
        self.variant_model.refresh_proximity()
        self.igv_acknowledged.clear()
        self.refresh_counts()

    def save_settings(self):
        self.config.pop('output_dir',None)
        self.config.update(background=self.background.isChecked(),
                     text_size=self.text_size.currentData(),
                     igv_distance_bp=self.igv_distance.value(),
                     sources=[s for s,c in self.source_checks.items() if c.isChecked()])
        try:atomic_write(self.config_path,json.dumps(self.config,ensure_ascii=False,indent=2));self.banner.setText('Settings saved')
        except Exception as exc:self.notify_error(str(exc))

    def work_root(self):
        return Path(self.temporary_workspace.name)

    def start_queue(self,mode='pending',chosen=None):
        if self.active:return
        # Qt's clicked signal may provide a boolean to a callable slot.
        if isinstance(mode,bool):mode='pending'
        if not self.active_analysis_id:
            self.notify_error('Import an analysis first.');return
        scope=self.active_session()
        if not any(v.selected for v in scope.variants):
            self.banner.setText('Ingen varianter valgt. Kryss av i Valgt-kolonnen.');return
        sources=sorted({source for id,source in chosen}) if mode=='chosen' else [s for s,c in self.source_checks.items() if c.isChecked()]
        if not sources:
            self.banner.setText('Velg minst én database.');return
        plan=build_search_plan(scope,sources,mode,chosen)
        if not plan:self.banner.setText('No searches to run');self.record_activity(f'{mode}: no searches to run');return
        neighbours=nearby_variants(scope.variants,self.variant_model.distance)
        signature=tuple(sorted((v.id,v.gene,v.locus,v.ref,v.alt,tuple(sorted(other.id for other,_ in neighbours[v.id])))
            for v in scope.variants if v.id in neighbours))
        if signature and signature not in self.igv_acknowledged:
            lines=[igv_message(v,neighbours[v.id]) for v in scope.variants if v.id in neighbours]
            choice=QMessageBox.question(self,'Sjekk IGV før databasesøk',
                '\n\n'.join(lines)+'\n\nFortsette med databasesøket?',
                QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)
            if choice!=QMessageBox.StandardButton.Yes:return
            self.igv_acknowledged.add(signature)
            self.record_activity(f'IGV-varsel bekreftet for nærliggende valgte varianter (≤{self.variant_model.distance} bp).')
        root=self.work_root()
        if root is None:return
        if not sources:self.notify_error('Select at least one source.');return
        try:credentials=browser_credentials({s:u for s,u in self.config.get('accounts',{}).items() if s in sources})
        except Exception:
            credentials={};self.record_activity('Saved credentials unavailable; using existing Edge sessions. Sign in through Settings if needed.')
        if self.activity:self.activity.secrets.update(value for key,value in credentials.items() if key.endswith('_password') and value)
        self.run_plan=plan;self.run_done=set();self.run_history_saved=set();self.run_id=uuid.uuid4().hex
        self.run_started=time.monotonic();self.run_state='Running';self.run_timer.start()
        self.session.history.append({'event':'run_start','run_id':self.run_id,'analysis_id':self.active_analysis_id,'mode':mode,'jobs':sorted(plan),
            'time':oslo_now().isoformat()})
        self.dirty=True
        self.control=QueueControl()
        worker=EvidenceWorker(scope,sources,root/'evidence',self.control,self.background.isChecked(),plan,credentials,
                              expand_after_normalization=mode!='chosen')
        worker.evidence.connect(self.accept_evidence);worker.progress.connect(self.queue_progress)
        worker.plan_changed.connect(self.update_search_plan)
        worker.identity_resolved.connect(self.accept_identity_resolution)
        worker.outcome.connect(self.queue_outcome);self.launch(worker)
        self.pause_btn.setEnabled(True);self.stop_btn.setEnabled(True);self.pause_btn.setText('Pause')
        self.progress.setRange(0,len(plan));self.progress.setValue(0);self.progress.setTextVisible(True)
        self.progress.setFormat('%v / %m');self.update_run_status()
        self.record_activity(f'{mode}: started {len(plan)} source searches')

    def rerun_selected(self):
        keys=self.selected_result_keys()
        if not keys:self.banner.setText('Select result rows to rerun');return
        checked={v.id for v in self.active_session().variants if v.selected}
        if any(id not in checked for id,source in keys):
            self.banner.setText('Check these variants in Workspace before rerunning their results.');return
        self.start_queue('chosen',keys)

    def queue_progress(self,message):
        if self.activity:message=self.activity.redact(message)
        self.record_activity(message);self.banner.setText(message[:220])

    def update_search_plan(self,plan):
        self.run_plan=set(plan)
        self.progress.setRange(0,len(self.run_plan));self.progress.setValue(len(self.run_done))
        self.update_run_status()

    def queue_outcome(self,message):
        self.run_state='Stopped' if self.control and self.control.stopped.is_set() else 'Completed'
        self.banner.setText(message);self.record_activity(message);self.update_run_status()

    def update_run_status(self):
        elapsed=int(time.monotonic()-self.run_started) if self.run_started else 0
        errors=review=matches=0
        for v in self.session.variants:
            for source in SOURCES:
                if (v.id,source) not in self.run_done:continue
                assessment=assess_evidence(v,v.evidence.get(source,{}),self.session)
                errors+=assessment.retryable
                review+=assessment.label in {'Review required','Review match'}
                matches+=assessment.label in {'Verified match','Review match'}
        self.live_status.setText(f'{self.run_state} · {len(self.run_done)}/{len(self.run_plan)} · {matches} matches · {errors} failed · {review} to review · {elapsed//60:02}:{elapsed%60:02}' if self.run_id else self.run_state)

    def accept_identity_resolution(self,id,payload):
        """Apply a worker's checked identity before its provider evidence arrives."""
        v=next((variant for variant in self.session.variants if variant.id==id),None)
        incoming=payload.get('variant') if isinstance(payload,dict) else None
        if v is None or not isinstance(incoming,Variant) or incoming.id!=id:return
        if (payload.get('analysis_id')!=v.analysis_id or incoming.analysis_id!=v.analysis_id
                or payload.get('input_fingerprint')!=v.fingerprint('')):return
        source_fields=('patient','source_file','source_hash','source_row','assembly')
        if any(getattr(incoming,key)!=getattr(v,key) for key in source_fields):return
        raw_fields=('_columns','_values','_sheet','_source_row_id','_annotation_group','_manual_variant')
        if any(incoming.raw.get(key)!=v.raw.get(key) for key in raw_fields):return
        proof=incoming.raw.get('_annotation_resolution')
        if not isinstance(proof,dict) or proof.get('status') not in {'verified','unresolved'}:return
        candidate=copy.deepcopy(v)
        fields=('gene','transcript','coding','protein','corrected_hgvs','controlled_genomic','nomenclature_verified')
        if v.raw.get('_manual_variant'):fields+=('locus','ref','alt')
        if proof.get('status')=='unresolved' and any(getattr(incoming,field)!=getattr(v,field) for field in fields):return
        for field in fields:setattr(candidate,field,copy.deepcopy(getattr(incoming,field)))
        candidate.raw['_annotation_resolution']=copy.deepcopy(proof)
        if proof.get('status')=='verified' and not annotation_resolution_current(candidate):return
        for field in fields:setattr(v,field,getattr(candidate,field))
        v.raw['_annotation_resolution']=candidate.raw['_annotation_resolution']
        self.session.history.append({'event':'annotation_resolution','id':id,
            'time':oslo_now().isoformat(),'resolution':copy.deepcopy(proof)})
        self.mark_dirty();self.refresh_variant_row(v);self.refresh_evidence()
        if self.current_variant is v:
            index=next((row for row,variant in enumerate(self.variant_model.variants) if variant is v),None)
            if index is not None:self.show_variant(self.proxy.mapFromSource(self.variant_model.index(index,0)))

    def accept_evidence(self,id,source,e):
        v=next((v for v in self.session.variants if v.id==id),None)
        if not v:return
        if source in ACCOUNT_PROVIDERS:
            if e.get('status') in {'login_required','authentication_failed'} or e.get('raw',{}).get('failure_kind')=='login_required':
                self.set_login_state(source,False)
            elif e.get('raw',{}).get('auth_verified') is True and source not in self.login_verified:
                self.set_login_state(source,True)
        if source=='Mutalyzer' and e.get('raw',{}).get('nomenclature_application',{}).get('applied') is True:
            if apply_confirmed_normalization(v,e['raw']):
                self.session.history.append({'event':'normalization_applied','id':v.id,
                    'time':oslo_now().isoformat(),**e['raw']['nomenclature_application']})
                row=next((i for i,item in enumerate(self.variant_model.variants) if item is v),None)
                if row is not None:
                    self.variant_model.dataChanged.emit(self.variant_model.index(row,0),self.variant_model.index(row,12))
                if self.current_variant is v:
                    self.hgvs_edit.setText(v.corrected_hgvs);self.genomic_edit.setText(v.controlled_genomic)
                    self.verified_check.setChecked(v.nomenclature_verified)
        key=(id,source)
        if key not in self.run_history_saved:
            previous=v.evidence.get(source)
            if previous:self.session.history.append({'event':'evidence_replaced','run_id':self.run_id,'id':id,'source':source,'evidence':copy.deepcopy(previous)})
            self.run_history_saved.add(key)
        e['run_id']=self.run_id;v.evidence[source]=e;self.dirty=True
        if self.current_variant is v and source=='Mutalyzer':self.show_normalization(v)
        if 'provisional_status' not in e.get('raw',{}):
            self.run_done.add(key);self.progress.setValue(len(self.run_done))
            assessment=assess_evidence(v,e,self.session)
            detail=''
            if assessment.retryable or e.get('status') in {'needs_review','error','network_error'}:
                detail=' | '+str(evidence_summary_text(e) or assessment.reason).replace('\n',' ')[:800]
                failure=e.get('raw',{}).get('failure') or v.raw.get('_annotation_resolution',{}).get('failure')
                if failure:detail+=' | '+str(failure.get('type',''))
            if source=='COSMIC':
                attempts=cosmic_attempt_summary(e)
                if attempts:detail+=' | '+attempts
            self.record_activity(f'{source} · {v.gene}: {assessment.label}'+detail)
        if source=='Mutalyzer' and self.current_variant is v:
            row=next((i for i,item in enumerate(self.variant_model.variants) if item is v),None)
            if row is not None:self.show_variant(self.proxy.mapFromSource(self.variant_model.index(row,0)))
        self.refresh_evidence();self.update_run_status()

    def pause_queue(self):
        if not self.control:return
        if self.control.paused.is_set():self.control.paused.clear();self.pause_btn.setText('Pause');self.run_state='Running'
        else:self.control.paused.set();self.pause_btn.setText('Resume');self.run_state='Pausing';self.banner.setText('Pausing at the next checkpoint')
        self.record_activity(self.run_state);self.update_run_status()

    def stop_queue(self):
        if self.control:self.control.stopped.set();self.control.paused.clear();self.run_state='Stopping';self.banner.setText('Stopping at the next checkpoint…');self.record_activity('Stopping');self.update_run_status()

    def login(self):
        if self.active:return
        source=self.login_source.currentText()
        username=self.account_username.text().strip();password=self.account_password.text()
        try:
            credentials={f'{source.lower()}_email':username,f'{source.lower()}_password':password} if password else browser_credentials({source:username})
        except Exception:
            credentials={};self.record_activity(f'{source}: saved credentials unavailable; opening manual Edge sign-in')
        if self.activity:self.activity.secrets.update(value for key,value in credentials.items() if key.endswith('_password') and value)
        self.login_verified.discard(source);self.refresh_login_indicators()
        self.account_status.setText('Logger inn…');self.account_status.setStyleSheet('color: #596454;')
        worker=LoginWorker(source,username,password,credentials)
        worker.result.connect(lambda result:self.login_result(worker,result))
        self.live_status.setText(f'{source}: Logger inn');self.record_activity(f'{source}: innlogging startet')
        self.launch(worker);self.banner.setText('Logg inn i Edge. Avbryt eller lukk vinduet for å gå tilbake.')

    def cancel_login(self):
        if not isinstance(self.active,LoginWorker):return
        self.active.requestInterruption();self.login_cancel_btn.setEnabled(False)
        self.banner.setText('Avbryter innlogging…')

    def login_result(self,worker,result):
        source=worker.source;confirmed=result.get('confirmed',False)
        if worker.isInterruptionRequested():confirmed=False
        message=result.get('message','')
        if confirmed:
            if result.get('credentials_verified'):
                self.config.setdefault('accounts',{})[source]=worker.username
            if worker.password and result.get('credentials_verified'):
                try:write_password(source,worker.username,worker.password)
                except Exception as exc:message+=' Passordet kunne ikke lagres.';self.record_activity(str(exc))
        worker.password='';self.account_password.clear()
        self.set_login_state(source,confirmed)
        self.live_status.setText('Idle');self.banner.setText(message);self.record_activity(message)

    def export(self):
        if self.active:return
        analysis=self.confirmed_analysis()
        if analysis is None:return
        if not any(v.selected for v in self.active_session().variants):
            self.banner.setText('Select variants before exporting.');return
        destination=QFileDialog.getExistingDirectory(self,'Save Excel report',str(self.last_export_directory or Path.home()))
        if not destination:return
        snapshot=copy.deepcopy(self.session)
        include_evidence=self.include_evidence.isChecked()
        worker=Worker(lambda:export_analysis(snapshot,analysis.id,Path(destination),include_evidence=include_evidence))
        worker.result.connect(lambda bundle:self.export_finished(bundle.paths))
        self.launch(worker);self.banner.setText('Exporting Excel…')

    def export_finished(self,paths):
        if paths:self.last_export_directory=Path(paths[0]).parent
        self.report_log.setPlainText('Reports exported:\n'+'\n'.join(map(str,paths)))
        self.exports_toggle.setChecked(True)
        self.open_export_btn.setEnabled(True)
        self.banner.setText('Excel export complete')
        self.record_activity(f'Exported analysis report ({len(paths)} Excel files)')

    def open_report_folder(self):
        if self.last_export_directory:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.last_export_directory.resolve())))

    def closeEvent(self,event):
        if self.active and self.active.isRunning():
            if isinstance(self.active,LoginWorker):
                self.close_after_login=True;self.cancel_login();event.ignore();return
            self.stop_queue();self.banner.setText('Wait for the current task to stop before closing.');event.ignore();return
        self.record_activity('Application closed')
        if self.activity:self.activity.close()
        self.temporary_workspace.cleanup()
        event.accept()
