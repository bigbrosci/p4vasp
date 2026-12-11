"""Sidebar "Analysis": grouped cards that open each analysis tool."""
from p4vasp.applet.Applet import Applet
from p4vasp.gtk3.analysis_hub import AnalysisHub, system_folder


class AnalysisApplet(Applet):
    menupath=None   # the Analysis menu lists the tools themselves

    def __init__(self):
        super().__init__()
        self.name='Analysis';self.gladefile='analysis.glade';self.gladename='applet_frame'
        self.hub=None

    def initUI(self):
        self.hub=AnalysisHub(self.open_tool)
        self.xml.get_widget('analysis_host').pack_start(self.hub,True,True,0)
        self.panel.show_all();self.refresh()

    def updateSystem(self,*_):
        self.refresh()

    def refresh(self):
        if self.hub is None:return
        system=self.system
        if system is None:
            from p4vasp.SystemPM import getCurrentSystemPM
            system=getCurrentSystemPM()
        self.hub.set_folder(system_folder(system))

    def open_tool(self,label):
        """Open a tool exactly as Analysis > label in the menu does."""
        from p4vasp.applet import getAppletFrame
        item=getAppletFrame().getMenuItem(['Analysis',label])
        item.activate()
