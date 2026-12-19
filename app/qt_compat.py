"""Qt bindings used by the desktop builds."""
import struct
import sys
from pathlib import Path

# The upstream Windows wheel contains CEF Python bindings through CPython 3.7.
USE_CEF = sys.platform == "win32" and sys.version_info[:2] == (3, 7)
QT5 = sys.platform == "win32" and struct.calcsize("P") == 4
# Use the packaged runtime, not the host CPU reported by Windows under emulation.
ARM_EDGE = (sys.platform == "win32" and getattr(sys, "frozen", False) and
            (Path(sys._MEIPASS)/"WxEdge"/"WxReader.EdgeHost.dll").is_file())
USE_WEBVIEW2 = (QT5 or ARM_EDGE) and not USE_CEF

if QT5:
    from PySide2 import QtCore, QtGui, QtWidgets, QtNetwork
    from PySide2.QtWidgets import QAction
else:
    from PySide6 import QtCore, QtGui, QtWidgets, QtNetwork
    from PySide6.QtGui import QAction

QCoreApplication = QtCore.QCoreApplication
QFile = QtCore.QFile
QIODevice = QtCore.QIODevice
QLocale = QtCore.QLocale
QObject = QtCore.QObject
QSize = QtCore.QSize
QStandardPaths = QtCore.QStandardPaths
QTimer = QtCore.QTimer
Qt = QtCore.Qt
Signal = QtCore.Signal
Slot = QtCore.Slot
QTime = QtCore.QTime
QUrl = QtCore.QUrl
QRectF = QtCore.QRectF
QLocalServer = QtNetwork.QLocalServer
QLocalSocket = QtNetwork.QLocalSocket
QPainter = QtGui.QPainter
QPen = QtGui.QPen
QCheckBox = QtWidgets.QCheckBox
QFrame = QtWidgets.QFrame
QListWidget = QtWidgets.QListWidget
QProgressBar = QtWidgets.QProgressBar
QScrollArea = QtWidgets.QScrollArea
QSizePolicy = QtWidgets.QSizePolicy
QHBoxLayout = QtWidgets.QHBoxLayout
QMessageBox = QtWidgets.QMessageBox
QTabWidget = QtWidgets.QTabWidget
QTimeEdit = QtWidgets.QTimeEdit
QColor = QtGui.QColor
QFont = QtGui.QFont
QIcon = QtGui.QIcon
QPixmap = QtGui.QPixmap
QTextBlockFormat = QtGui.QTextBlockFormat
QTextOption = QtGui.QTextOption
QApplication = QtWidgets.QApplication
QComboBox = QtWidgets.QComboBox
QDialog = QtWidgets.QDialog
QFileDialog = QtWidgets.QFileDialog
QGridLayout = QtWidgets.QGridLayout
QLabel = QtWidgets.QLabel
QLineEdit = QtWidgets.QLineEdit
QMainWindow = QtWidgets.QMainWindow
QMenu = QtWidgets.QMenu
QPushButton = QtWidgets.QPushButton
QSpinBox = QtWidgets.QSpinBox
QStatusBar = QtWidgets.QStatusBar
QSystemTrayIcon = QtWidgets.QSystemTrayIcon
QTextBrowser = QtWidgets.QTextBrowser
QToolBar = QtWidgets.QToolBar
QVBoxLayout = QtWidgets.QVBoxLayout
QWidget = QtWidgets.QWidget

def exec_qt(obj):
    return obj.exec_() if QT5 else obj.exec()
