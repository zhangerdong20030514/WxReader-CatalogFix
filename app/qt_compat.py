"""Qt bindings used by the desktop builds."""
import struct
import sys

# The upstream Windows wheel contains CEF Python bindings through CPython 3.7.
USE_CEF = sys.platform == "win32" and sys.version_info[:2] == (3, 7)
QT5 = USE_CEF and struct.calcsize("P") == 4

if QT5:
    from PySide2 import QtCore, QtGui, QtWidgets
    from PySide2.QtWidgets import QAction
else:
    from PySide6 import QtCore, QtGui, QtWidgets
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
