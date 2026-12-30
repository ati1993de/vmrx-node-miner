import unittest
from unittest.mock import patch, MagicMock
from ui_i18n import tr,set_language,language,bi
from rpc_client import VMRXRpc,RpcError
from wallet_backend import WalletError
from app import App

class I18nTests(unittest.TestCase):
 def tearDown(self):set_language('de')
 def test_roundtrip(self):
  set_language('en');self.assertEqual(tr('Übersicht'),'Overview');self.assertEqual(tr('Wallet-Dienst'),'Wallet service');self.assertEqual(tr('Guthaben / verfügbar (VMRX)'),'Balance / unlocked (VMRX)')
  set_language('de');self.assertEqual(tr('Overview'),'Übersicht');self.assertEqual(tr('Wallet service'),'Wallet-Dienst');self.assertEqual(tr('Balance / unlocked (VMRX)'),'Guthaben / verfügbar (VMRX)')
 def test_technical_values_unchanged(self):
  for lang in ('de','en'):
   set_language(lang);self.assertEqual(tr('97byte-secret-technical-value'),'97byte-secret-technical-value')
 def test_genesis_guard(self):
  with patch('wallet_backend.verify_vmrx_daemon',side_effect=WalletError('wrong genesis')):
   with self.assertRaises(RpcError):VMRXRpc().verify_identity()
 def test_wrong_genesis_prevents_mining(self):
  ui=MagicMock();ui.address.get.return_value='E'+'a'*94;ui.threads.get.return_value=1;ui.rpc_port.get.return_value='29781';ui.background_mining.get.return_value=False
  with patch('app.messagebox.askyesno',return_value=True):App.start_mining(ui)
  job=ui._task.call_args.args[1]
  with patch('app.VMRXRpc') as factory:
   client=factory.return_value;client.verify_identity.side_effect=RpcError('wrong genesis')
   with self.assertRaises(RpcError):job()
   client.start_mining.assert_not_called()
