from utils import xml2dict

# A standard UPnP SOAP Fault as returned by a DLNA renderer rejecting
# SetAVTransportURI. Per the UPnP DeviceProtocol spec, the UPnPError
# element's namespace is urn:schemas-upnp-org:control-1-0.
SOAP_FAULT_XML = """<?xml version="1.0"?>
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
            s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">
<s:Body>
<s:Fault>
<faultcode>s:Client</faultcode>
<faultstring>UPnPError</faultstring>
<detail>
<UPnPError xmlns="urn:schemas-upnp-org:control-1-0">
<errorCode>716</errorCode>
<errorDescription>Resource Not Found</errorDescription>
</UPnPError>
</detail>
</s:Fault>
</s:Body>
</s:Envelope>"""


def test_soap_fault_upnp_error_code_is_parsed():
    """errorCode must be reachable at Envelope.Body.Fault.detail.UPnPError."""
    info = xml2dict(SOAP_FAULT_XML)
    assert info.Envelope.Body.Fault.detail.UPnPError.get("errorCode") == "716"


def test_soap_fault_upnp_error_description_is_parsed():
    info = xml2dict(SOAP_FAULT_XML)
    assert (
        info.Envelope.Body.Fault.detail.UPnPError.get("errorDescription")
        == "Resource Not Found"
    )
