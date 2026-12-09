var intHandle = 0;
var updateInterval = 1;
var needsRefresh = true;

var gadgetWidth = 130;
var gadgetHeight = 100;

var sRegkey1 = 'HKCU\\Software\\FinalWire\\AIDA64\\VistaSidebar\\';
var sRegkey2 = 'HKLM\\Software\\FinalWire\\AIDA64\\VistaSidebar\\';
var sRegkey3 = 'HKLM\\SOFTWARE\\Wow6432Node\\FinalWire\\AIDA64\\VistaSidebar\\';

var WshShell = new ActiveXObject("WScript.Shell");

var scaleDocked = 1;
var scaleUndocked = 1.4;

System.Gadget.settingsUI = "settings.html";

System.Gadget.onDock = CheckDockState;
System.Gadget.onUndock = CheckDockState;
System.Gadget.onSettingsClosed = settingsClosed;

function settingsClosed(event)
{
	if (event.closeAction == event.Action.commit)
	{
		loadSettings();
		applySettings();
	}
}

function applySettings() {
	document.body.style.filter = 'progid:DXImageTransform.Microsoft.Gradient(GradientType=0, '+
	'StartColorStr="'+mySetting.bkTopColor+'",EndColorStr="'+mySetting.bkBottomColor+'")';
	
	document.body.style.backgroundColor = mySetting.bkTopColor;
	
	document.body.style.color = mySetting.bkHeaderColor;
	document.body.style.borderColor = mySetting.bkBorderColor;
	contents.style.color = mySetting.bkHeaderColor;
	
	if(mySetting.wrapText == true) contents.style.whiteSpace = 'normal';
	else contents.style.whiteSpace = 'nowrap';
		
	if(mySetting.showHeader == true) header.style.display = 'block';
	else header.style.display = 'none';
	
	switch (mySetting.textAlign) {
		case '0': 
			contents.className = 'leftalign';
		break;
		case '1': 
			contents.className = 'rightalign';
		break;
		case '2': 
			contents.className = 'centeralign';
		break;
		case '3': 
			contents.className = 'justifyalign';
		break;
	
	}
}

function init() {
	loadSettings();
	applySettings();
	updateGadget();	
	intHandle=setInterval("updateGadget()",updateInterval*1000);
	setInterval("refreshGadget()",100);		
	
	header.innerHTML = 'AIDA64 Extreme';
}

function updateGadget() {
	
	var sRegKey = 0;
	var output = '';

	try {
		var items=WshShell.RegRead(sRegkey1+'List');
		var sRegKey = sRegkey1;
	}
	catch(err) { }
	
	if(sRegKey == 0)
	try {
		var items=WshShell.RegRead(sRegkey2+'List');
		var sRegKey = sRegkey2;
	}
	catch(err) { }
	
	if(sRegKey == 0)
	try {
		var items=WshShell.RegRead(sRegkey3+'List');
		var sRegKey = sRegkey3;
	}
	catch(err) { }

	if(sRegKey != 0) {
	
		if(needsRefresh == true) {
			loadSettings();
			applySettings();
			needsRefresh = false;
		}
	
		try {
			var iarray = items.split(',');
		
			for (var i=0; i<iarray.length; i++) {
				s1=sRegKey+'Label.'+iarray[i];
				s2=sRegKey+'Value.'+iarray[i];
				s3=sRegKey+'Style.'+iarray[i];
			
				try	{
					var sLabel = ''
					if(mySetting.showLabel == true)	sLabel = WshShell.RegRead(s1);
					output += '<li style = "'+WshShell.RegRead(s3)+'">';
					if(sLabel != '') output += '<span class="label">'+sLabel+'</span>: ';
					output += '<span class="value">'+WshShell.RegRead(s2)+'</span>';
					output += '</li>';
				}
				catch(err)
				{
				output = 'Cannot load data';
				}		
			}
		}
		catch(err) { }
			
	}
	else {
		contents.style.whiteSpace = 'normal';
		header.style.display = 'block';
		output='<li><span class="wrap">AIDA64 is not running or the Desktop Gadget support is not activated in AIDA64 Preferences.</span></li>';
		needsRefresh = true;
	}
	
	contents.innerHTML='<ul>'+output+'</ul>';
	refreshGadget();
}

function refreshGadget() {
	gadgetHeight = container.offsetHeight+2;
	document.body.style.height = gadgetHeight;	
}

function CheckDockState() {
    var oBody = document.body.style;

    if (System.Gadget.docked) {
        oBody.width = gadgetWidth*scaleDocked;
		gadgetHeight = container.offsetHeight+2;
		oBody.height = gadgetHeight;
    }
    else {
        oBody.width = gadgetWidth*scaleUndocked;
		gadgetHeight = container.offsetHeight+2;
		oBody.height = gadgetHeight;
    }
}