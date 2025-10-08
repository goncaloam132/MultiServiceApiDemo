from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
import grpc
import api.grpc.server_services_pb2 as server_services_pb2
import api.grpc.server_services_pb2_grpc as server_services_pb2_grpc
from rest_api_server.settings import GRPC_PORT, GRPC_HOST
import os


class QueryXMLView(APIView):
    def post(self, request, *args, **kwargs):
        """
        Recebe o caminho do XML e a consulta XPath, envia ao servidor gRPC e retorna os resultados.
        """
        xml_path = request.data.get("xml_path")
        xquery_query = request.data.get("xquery_query")

        if not xml_path or not xquery_query:
            return Response({"error": "'xml_path' e 'xquery_query' são obrigatórios."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            # Estabelecer a conexão gRPC
            with grpc.insecure_channel(f"{GRPC_HOST}:{GRPC_PORT}") as channel:
                stub = server_services_pb2_grpc.XMLQueryServiceStub(channel)

                # Chamar o serviço gRPC
                response = stub.QueryXML(server_services_pb2.QueryRequest(
                    xml_path=xml_path,
                    xquery_query=xquery_query
                ))

            # Checar erros no retorno do serviço gRPC
            if response.error:
                return Response({"error": response.error}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

            # Concatenar os resultados para formar um único documento XML
            results_xml = "\n".join(response.results)

            # Retornar a resposta como XML
            return Response(results_xml, content_type="application/xml", status=status.HTTP_200_OK)

        except grpc.RpcError as e:
            return Response({"error": f"Erro gRPC: {e.details()}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

