"""Sidebar "AI chat": summary of the current model to paste into a chat."""
from p4vasp.applet.Applet import Applet
from p4vasp.gtk3.chat_context import ChatContextPage


class ChatContextApplet(Applet):
    menupath=['Edit','AI chat']

    def __init__(self):
        super().__init__()
        self.name='AI chat';self.gladefile='chat_context.glade';self.gladename='applet_frame'
        self.page=None

    def initUI(self):
        self.page=ChatContextPage(self.capture)
        self.xml.get_widget('chat_context_host').pack_start(self.page,True,True,0)
        self.panel.show_all();self.capture()

    def updateSystem(self,*_):
        self.capture()

    def capture(self):
        """Snapshot the system (or its current Show frame) and refresh the text."""
        if self.page is None:return
        from p4vasp.chat_context import capture_structure
        from p4vasp.applet.StructureWindowApplet import StructureWindowApplet
        from p4vasp.applet import applets
        system=self.system
        if system is None:
            from p4vasp.SystemPM import getCurrentSystemPM
            system=getCurrentSystemPM()
        try:
            viewer=applets().findActive(StructureWindowApplet)
            structure,source=capture_structure(system,viewer)
        except Exception as error:
            structure,source=None,'Cannot read the active system: %s'%error
        self.page.load(structure,source,(lambda:system.INCAR) if system is not None else None)
