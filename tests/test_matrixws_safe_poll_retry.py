import unittest
from unittest.mock import patch
from tools.matrixws_client import MatrixWSConfig,MatrixWSError,wait_for_batch_result,wait_for_async_result

class PollRetryTests(unittest.TestCase):
    def setUp(self):
        self.config=MatrixWSConfig('https://example.test','env','start','app','secret')
    def result(self,status=200,**body):return {'ok':status==200,'status_code':status,'json':body,'text':''}
    def test_transient_read_retries_same_uuid_and_never_starts_another_batch(self):
        with patch('tools.matrixws_client.call_batch_response',side_effect=[self.result(502),self.result(500,Exception='AlreadyLocked'),self.result()]) as read,patch('tools.matrixws_client.call_async') as start:
            sleeps=[];result=wait_for_batch_result(self.config,'same-uuid',sleep=sleeps.append)
        self.assertTrue(result['ok']);self.assertEqual(sleeps,[2,4]);start.assert_not_called()
        self.assertTrue(all(call.args[1]=='same-uuid' for call in read.call_args_list))
    def test_retry_budget_and_permanent_failures(self):
        for status,body,expected in [(502,{},3),(500,{'Exception':'BATCH_NOT_FOUND'},1),(401,{},1)]:
            with patch('tools.matrixws_client.call_batch_response',return_value=self.result(status,**body)) as read,self.assertRaises(MatrixWSError):
                wait_for_batch_result(self.config,'uuid',sleep=lambda _:None)
            self.assertEqual(read.call_count,expected)
    def test_start_error_without_uuid_is_not_retried(self):
        with patch('tools.matrixws_client.call_async',return_value=self.result(500,Exception='AlreadyLocked')) as start,self.assertRaises(MatrixWSError):
            wait_for_async_result(self.config,{})
        self.assertEqual(start.call_count,1)
    def test_waiting_batch_is_not_a_failure(self):
        with patch('tools.matrixws_client.call_batch_response',side_effect=[self.result(500,Exception='BATCH_NOT_FINISHED'),self.result()]):
            self.assertTrue(wait_for_batch_result(self.config,'uuid',sleep=lambda _:None)['ok'])
