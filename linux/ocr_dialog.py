"""Explicit verification of a single immutable screenshot in Snapline's Qt editor."""
import json
import os
import signal
import sys
from pathlib import Path

from shelf import C,G,W,t
from report import validate_review


class OcrDialog(W.QDialog):
    def __init__(self, picture, previous, parent):
        super().__init__(parent)
        self.picture=picture
        self.approved=None
        self.response=None
        self.proc=None
        self.setWindowTitle(t('Review screenshot text','审阅截图文字'))
        self.resize(980,610)
        main=W.QVBoxLayout(self)
        controls=W.QHBoxLayout()
        self.layout_mode=W.QComboBox()
        self.layout_mode.addItem(t('Plain text','普通文本'),'text')
        self.layout_mode.addItem(t('Complete ruled grid','完整有框表格'),'grid')
        self.language=W.QComboBox()
        self.language.addItem(t('English and Simplified Chinese','英文和简体中文'),'eng+chi_sim')
        self.language.addItem(t('English','英文'),'eng')
        self.language.addItem(t('Simplified Chinese','简体中文'),'chi_sim')
        self.start=W.QPushButton(t('Recognize locally','本地识别'))
        self.start.clicked.connect(self.run)
        self.layout_mode.currentIndexChanged.connect(self._options_changed)
        self.language.currentIndexChanged.connect(self._options_changed)
        self.stop=W.QPushButton(t('Stop recognition','停止识别'))
        self.stop.setEnabled(False)
        self.stop.clicked.connect(self.stop_run)
        for w in (self.layout_mode,self.language,self.start,self.stop):controls.addWidget(w)
        main.addLayout(controls)
        self.status=W.QLabel(t('No automatic export. Compare with the original before approving.','不会自动导出，请对照原图校对后确认。'))
        self.status.setWordWrap(True);self.status.setTextFormat(C.Qt.PlainText)
        main.addWidget(self.status)
        panes=W.QSplitter()
        self.left=W.QLabel()
        self.left.setAlignment(C.Qt.AlignCenter)
        raw=G.QPixmap();raw.loadFromData(picture.preview,'PNG');self.pix=raw
        self.left.setPixmap(raw.scaled(460,400,C.Qt.KeepAspectRatio,C.Qt.SmoothTransformation))
        self.left.setAccessibleName(t('Original screenshot','原始截图'))
        self.scroll=W.QScrollArea()
        self.scroll.setWidget(self.left)
        self.scroll.setWidgetResizable(True)
        panes.addWidget(self.scroll)
        self.edit=W.QStackedWidget()
        self.text=W.QPlainTextEdit();self.text.setPlaceholderText(t('Recognized text appears here for review','识别后的文字会在此显示，可校对'))
        self.text.setAccessibleName(t('Review editable text','可编辑识别文字'))
        self.table=W.QTableWidget();self.table.setAccessibleName(t('Review editable cells','可编辑识别表格'))
        self.edit.addWidget(self.text);self.edit.addWidget(self.table)
        self.text.setReadOnly(True)
        panes.addWidget(self.edit);panes.setSizes([470,470]);main.addWidget(panes,1)
        self.confirm=W.QCheckBox(t('I checked the text and reading order against the original','我已对照原图核对文字和阅读顺序'))
        self.confirm.setEnabled(False);self.confirm.toggled.connect(self.enable_apply)
        self.text.textChanged.connect(self._content_changed)
        self.table.itemChanged.connect(self._content_changed)
        main.addWidget(self.confirm)
        self.zoom=W.QCheckBox(t('Show full-size original with scrolling','以原像素显示并滚动查看'))
        self.zoom.setEnabled(len(picture.png) <= 24_000_000 and picture.width * picture.height <= 8_000_000)
        self.zoom.toggled.connect(self.zoom_original)
        main.addWidget(self.zoom)
        row=W.QDialogButtonBox(W.QDialogButtonBox.Cancel)
        self.apply=row.addButton(t('Use reviewed result','加入已审阅结果'),W.QDialogButtonBox.AcceptRole)
        self.image_only=row.addButton(t('Keep only image','仅保留图片'),W.QDialogButtonBox.ActionRole)
        self.apply.setEnabled(False);self.apply.clicked.connect(self.commit)
        self.image_only.clicked.connect(self.clear_result)
        row.rejected.connect(self.reject);main.addWidget(row)
        self.timeout=C.QTimer(self);self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(self.stop_run)
        if previous is not None:
            self.layout_mode.blockSignals(True)
            self.layout_mode.setCurrentIndex(1 if previous[0]=='grid' else 0)
            self.layout_mode.blockSignals(False)
            self.see_result({'state':'review','kind':previous[0],
                             'rows':previous[1]} if previous[0]=='grid' else
                            {'state':'review','kind':previous[0],'text':previous[1]})
            self.status.setText(t('Showing the previously approved result. Changes require confirmation again.',
                                  '当前显示此前确认的结果。修改内容后需重新确认。'))

    def zoom_original(self, full):
        if full:
            p=G.QPixmap()
            if p.loadFromData(self.picture.png,'PNG'):
                self.scroll.setWidgetResizable(False)
                self.left.setPixmap(p)
                self.left.resize(p.size())
                return
        self.scroll.setWidgetResizable(True)
        self.left.setPixmap(self.pix.scaled(460,400,C.Qt.KeepAspectRatio,C.Qt.SmoothTransformation))

    def enable_apply(self):
        self.apply.setEnabled(self.proc is None and self.confirm.isChecked() and self.response is not None)

    def _content_changed(self):
        self.confirm.setChecked(False)

    def _options_changed(self):
        if self.proc is None:
            self.see_result({'state':'inactive'})

    def run(self):
        if self.proc is not None:return
        self.response=None;self.confirm.setChecked(False);self.confirm.setEnabled(False);self.enable_apply()
        self.text.clear();self.table.setRowCount(0);self.edit.setCurrentWidget(self.text)
        self.text.setReadOnly(True)
        if len(self.picture.png)>24_000_000 or self.picture.width*self.picture.height>8_000_000:
            self.status.setText(t('This picture exceeds the local OCR limit; the original can still be exported.',
                                  '截图超出本地文字识别限制，仍可导出原图。'))
            return
        worker=Path(__file__).with_name('ocr_worker.py')
        model_path=Path(os.environ.get('SNAPLINE_OCR_MODEL_DIR') or Path.home()/'.local/share/Snapline/ocr-4.1.0')
        p=C.QProcess(self);self.proc=p
        p.setProgram(sys.executable)
        p.setArguments(['-I','-B',str(worker),'--models',str(model_path),
                        '--mode',self.layout_mode.currentData(),'--language',self.language.currentData()])
        p.started.connect(self._on_ocr_started)
        p.finished.connect(self._on_ocr_finished)
        p.errorOccurred.connect(self._on_ocr_error)
        for c in (self.language,self.layout_mode,self.start):c.setEnabled(False)
        self.stop.setEnabled(True)
        self.status.setText(t('Recognizing locally. No text has been added.','正在本地识别；尚未加入文字。'))
        self.timeout.start(22_000)
        p.start()

    def _on_ocr_started(self):
        if self.proc:
            self.proc.write(self.picture.png);self.proc.closeWriteChannel()

    def kill_worker(self,p):
        if p is None or p.state()==C.QProcess.NotRunning:return
        n=int(p.processId())
        try:
            if n>0 and os.getpgid(n)==n:os.killpg(n,signal.SIGKILL)
            else:p.kill()
        except ProcessLookupError:pass

    def stop_run(self):
        p=self.proc
        if p is not None:
            self.proc=None;self.timeout.stop();self.kill_worker(p)
            p.waitForFinished(150)
            self.release(p)
            self.see_result({'state':'cancelled'})

    def release(self,p):
        for c in (self.language,self.layout_mode,self.start):c.setEnabled(True)
        self.stop.setEnabled(False)
        p.deleteLater()

    def _on_ocr_error(self,error):
        if self.proc is not None and error==C.QProcess.FailedToStart:
            p=self.proc;self.proc=None;self.timeout.stop();self.release(p)
            self.see_result({'state':'unavailable'})

    def _on_ocr_finished(self,code,status):
        if self.proc is None:return
        p=self.proc;self.proc=None;self.timeout.stop()
        try:
            raw=bytes(p.readAllStandardOutput())
            result=json.loads(raw) if code==0 and len(raw)<160_000 else {'state':'unavailable'}
            if not isinstance(result,dict):result={'state':'unavailable'}
        except (ValueError,UnicodeError):result={'state':'unavailable'}
        self.release(p);self.see_result(result)

    def see_result(self,result):
        self.response=None;self.confirm.setChecked(False);self.confirm.setEnabled(False)
        self.text.clear();self.text.setReadOnly(True);self.table.setRowCount(0)
        self.edit.setCurrentWidget(self.text)
        state=result.get('state')
        if state!='review':
            if state=='unavailable':
                model=result.get('model')
                label=(model+'.traineddata: ') if model in ('eng','chi_sim') else ''
                path=Path(os.environ.get('SNAPLINE_OCR_MODEL_DIR') or Path.home()/'.local/share/Snapline/ocr-4.1.0')
                errors={
                    'model_directory_missing': t('Model directory not found','找不到模型目录'),
                    'model_missing': t('Required language file missing','缺少所选语言文件'),
                    'model_unreadable': t('Required language file not readable','无法读取所选语言文件'),
                    'model_hash_mismatch': t('Checksum differs: damaged file or wrong model version','校验值不符：文件损坏或模型版本不匹配'),
                    'engine_missing': t('Install the optional tesseract-ocr engine','请安装可选 tesseract-ocr 引擎'),
                }
                note=label+errors.get(result.get('reason'),t('Offline OCR unavailable','离线识别不可用'))
                note+=' ('+str(path)+'). '+t('See /usr/share/snapline-preview/OCR.md. You can keep just the image.',
                                              '请查阅 /usr/share/snapline-preview/OCR.md；仍可仅保留原图。')
            elif state=='cancelled':
                note=t('Recognition stopped. No draft text will be exported.','识别已停止，不会导出候选文字。')
            else:
                reasons={
                    'multiple text blocks or possible columns':t('Multiple blocks or possible columns; order is not established.',
                                                                '检测到多个文字区块或疑似分栏，阅读顺序无法确定。'),
                    'grid exceeds 24-cell review limit':t('Local grid review is limited to 24 cells.',
                                                          '本地表格审阅最多支持 24 格。'),
                    'no readable text':t('No readable text.','未检测到可读文字。'),
                    'low OCR token score':t('At least one word has a low OCR score.','至少有一个词的识别分数偏低。'),
                    'blank, unreadable or low-score grid cell':t('A cell is blank, unreadable or has a low OCR score.',
                                                                '至少有一格为空、不可读或识别分数偏低。'),
                    'interrupted rule: merge or ambiguous grid':t('Interrupted rules suggest merged or uncertain cells.',
                                                                  '边线中断，疑似合并或无法确认单元格。'),
                    'visible material outside the isolated grid':t('There is visible material outside the grid.',
                                                                   '表格外围还有可见内容。'),
                }
                note=reasons.get(result.get('reason'),t('No reliable supported structure.',
                                                       '未找到可靠的受支持结构。'))
                note+=' '+t('The original image can still be exported.','仍可导出原图。')
                if isinstance(result.get('lowest_ocr_score'),(int,float)):
                    note+=' '+t('Lowest OCR score: ','最低识别分数：')+f"{result['lowest_ocr_score']:.1f}/100"
            self.status.setText(note);self.enable_apply();return
        key=result.get('kind')
        try:
            if key=='grid':
                cells=tuple(tuple(r) for r in result['rows']);validate_review(('grid',cells))
                self.table.setRowCount(len(cells));self.table.setColumnCount(len(cells[0]))
                for i,row in enumerate(cells):
                    for j,value in enumerate(row):self.table.setItem(i,j,W.QTableWidgetItem(value))
                self.table.horizontalHeader().setSectionResizeMode(W.QHeaderView.Stretch)
                self.edit.setCurrentWidget(self.table)
            elif key=='text':
                validate_review(('text',result['text']))
                self.text.setPlainText(result['text']);self.text.setReadOnly(False)
            else:raise ValueError()
        except (KeyError,TypeError,ValueError):
            self.see_result({'state':'unavailable'});return
        self.response=key
        note=t('Review every cell or line. This does not reconstruct code, columns or merged cells.',
               '请逐格或逐行核对。不还原代码、分栏或合并单元格。')
        scores=result.get('word_confidence_min_by_cell' if key=='grid' else 'word_confidence')
        if scores and all(isinstance(x,(float,int)) for x in scores):
            note+=' '+t('Lowest model score, not a probability: ','最低模型分数（不是正确率）：')+f'{min(scores):.1f}/100'
        self.status.setText(note)
        self.confirm.setEnabled(True);self.enable_apply()

    def commit(self):
        if not self.apply.isEnabled():return
        if self.response=='grid':
            data=('grid',tuple(tuple(self.table.item(i,j).text() if self.table.item(i,j) else ''
                                     for j in range(self.table.columnCount())) for i in range(self.table.rowCount())))
        else:data=('text',self.text.toPlainText())
        try:validate_review(data)
        except ValueError:
            self.status.setText(t('Empty or invalid reviewed content. Use the image-only option instead.',
                                  '审阅内容为空或无效，可改为仅保留图片。'));return
        self.approved=data;self.accept()

    def clear_result(self):
        self.approved=None;self.accept()

    def done(self,result):
        if self.proc is not None:self.stop_run()
        super().done(result)
