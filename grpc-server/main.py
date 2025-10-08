import os
import grpc
import logging
import pg8000
import csv
import xml.etree.ElementTree as ET
from xml.dom import minidom
from concurrent import futures
from lxml import etree  # Biblioteca para validação XML com XSD
from settings import GRPC_SERVER_PORT, MAX_WORKERS, MEDIA_PATH, DBNAME, DBUSERNAME, DBPASSWORD, DBHOST, DBPORT, RABBITMQ_HOST, RABBITMQ_PORT, RABBITMQ_PW, RABBITMQ_USER
import server_services_pb2_grpc
import server_services_pb2
import pika

# Configure logging
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
logging.basicConfig(level=logging.INFO, format=LOG_FORMAT)
logger = logging.getLogger("FileService")

def clean_element_name(name):
    """Clean and sanitize element names for XML compatibility."""
    return name.replace(" ", "_").replace("-", "_")

def escape_value(value):
    """Escape XML values to avoid invalid characters."""
    return value.strip()

def determine_field_type(value):
    """Determine the XSD type based on a sample value."""
    try:
        float(value)
        return "xs:float" if "." in value else "xs:integer"
    except ValueError:
        return "xs:string"
    
def validate_xsd(xsd_content):
    """Valida o esquema XSD para garantir que está bem formado."""
    try:
        etree.XMLSchema(etree.XML(xsd_content.encode('utf-8')))
        logger.info("O esquema XSD é válido.")
        return True
    except etree.XMLSchemaParseError as e:
        logger.error(f"Erro ao validar o esquema XSD: {e}")
        return False
    except Exception as e:
        logger.error(f"Erro inesperado ao validar o esquema XSD: {e}")
        return False


def generate_xsd(csv_file):
    """Gera um esquema XSD com base no arquivo CSV e retorna o conteúdo XSD."""
    try:
        with open(csv_file, newline='', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            fieldnames = reader.fieldnames

            # Amostrar valores para determinar tipos
            sample_row = next(reader)
            field_types = {field: determine_field_type(sample_row[field]) for field in fieldnames}

            # Início do XSD
            xsd = """<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
    <xs:element name="root">
        <xs:complexType>
            <xs:sequence>
"""
            # Definir elementos para cada campo no CSV
            for field in fieldnames:
                field_name = clean_element_name(field)
                field_type = field_types[field]
                xsd += f'            <xs:element name="{field_name}" type="{field_type}"/>\n'

            # Finalizar o XSD
            xsd += """
        </xs:sequence>
    </xs:complexType>
</xs:element>
</xs:schema>
"""
            return xsd

    except Exception as e:
        logger.error(f"Erro ao gerar XSD: {e}")
        return None

def validate_xml_with_xsd(xml_content, xsd_content):
    """Valida um arquivo XML usando um esquema XSD."""
    try:
        xmlschema_doc = etree.XML(xsd_content.encode('utf-8'))
        xmlschema = etree.XMLSchema(xmlschema_doc)
        xml_doc = etree.fromstring(xml_content.encode('utf-8'))
        xmlschema.assertValid(xml_doc)
        return True
    except etree.DocumentInvalid as e:
        logger.error(f"Erro de validação XML: {e}")
        return False
    except Exception as e:
        logger.error(f"Erro inesperado na validação XML: {e}")
        return False

def csv_to_xml(csv_file):
    """Converte um arquivo CSV para um arquivo XML formatado e retorna o conteúdo XML."""
    try:
        with open(csv_file, newline='', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            root = ET.Element("root")  # Raiz do XML
            
            for row in reader:
                item = ET.SubElement(root, "item")  # Novo elemento para cada linha do CSV
                for key, value in row.items():
                    element_name = clean_element_name(key)
                    element_value = escape_value(value)
                    
                    if element_value:
                        element = ET.SubElement(item, element_name)
                        element.text = element_value
            
            # Converter para string formatada
            xml_str = ET.tostring(root, encoding='utf-8', method='xml')
            parsed = minidom.parseString(xml_str)
            return parsed.toprettyxml(indent="  ")

    except Exception as e:
        logger.error(f"Erro ao converter CSV para XML: {e}")
        return None

class SendFileService(server_services_pb2_grpc.SendFileServiceServicer):
    def __init__(self, *args, **kwargs):
        pass

    def SendFile(self, request, context):
        os.makedirs(MEDIA_PATH, exist_ok=True)
        # Caminho para o arquivo CSV
        file_path = os.path.join(MEDIA_PATH, request.file_name + request.file_mime)
        # Caminho para o arquivo XML
        xml_output_path = os.path.join(MEDIA_PATH, f"{request.file_name}.xml")
        # Caminho para o arquivo XSD
        xsd_output_path = os.path.join(MEDIA_PATH, f"{request.file_name}.xsd")

        ficheiro_em_bytes = request.file

        # Salva o arquivo CSV no volume
        with open(file_path, 'wb') as f:
            f.write(ficheiro_em_bytes)

        logger.info(f"Arquivo CSV salvo em: {file_path}")

        try:
            # Gera o esquema XSD com base no CSV
            xsd_content = generate_xsd(file_path)
            if xsd_content:
                # Valida o XSD gerado
                if validate_xsd(xsd_content):
                    with open(xsd_output_path, 'w', encoding='utf-8') as xsd_file:
                        xsd_file.write(xsd_content)
                    logger.info(f"Arquivo XSD salvo em: {xsd_output_path}")
                else:
                    raise ValueError("O esquema XSD gerado não é válido.")

            # Converte o arquivo CSV para XML e salva no volume
            xml_content = csv_to_xml(file_path)
            with open(xml_output_path, 'w', encoding='utf-8') as xml_file:
                xml_file.write(xml_content)
            # if xml_content:
            #     # Valida o XML gerado contra o XSD
            #     if validate_xml_with_xsd(xml_content, xsd_content):
            #         with open(xml_output_path, 'w', encoding='utf-8') as xml_file:
            #             xml_file.write(xml_content)
            #         logger.info(f"Arquivo XML salvo em: {xml_output_path}")
            #     else:
            #         raise ValueError("O arquivo XML não é válido em relação ao esquema XSD gerado.")

            # Conectar ao banco de dados
            conn = pg8000.connect(user=DBUSERNAME, password=DBPASSWORD, host=DBHOST, port=DBPORT, database=DBNAME)
            cursor = conn.cursor()

            # Criar tabelas se necessário
            self.create_tables(cursor)

            # Processar o arquivo CSV e inserir dados no banco de dados
            with open(file_path, 'r') as csv_file:
                reader = csv.DictReader(csv_file)
                for row in reader:
                    self.insert_data(cursor, row)

            # Commit das alterações
            conn.commit()

            # Resposta indicando o sucesso e o caminho do XML
            return server_services_pb2.SendFileResponseBody(success=True)

        except Exception as e:
            logger.error(f"Erro: {str(e)}", exc_info=True)
            context.set_details(f"Falha: {str(e)}")
            context.set_code(grpc.StatusCode.INTERNAL)
            return server_services_pb2.SendFileResponseBody(success=False)

    def SendFileChunks(self, request_iterator, context):
        try:
            # Estabelecendo conexão com o RabbitMQ
            rabbit_connection = pika.BlockingConnection(
                pika.ConnectionParameters(
                    host=RABBITMQ_HOST,
                    port=RABBITMQ_PORT,
                    credentials=pika.PlainCredentials(RABBITMQ_USER, RABBITMQ_PW)
                )
            )
            rabbit_channel = rabbit_connection.channel()
            rabbit_channel.queue_declare(queue='csv_chunks')

            # Criando o diretório para salvar os arquivos
            os.makedirs(MEDIA_PATH, exist_ok=True)
            file_name = None
            file_chunks = []  # Armazenar todos os chunks na memória

            # Processando os chunks recebidos
            for chunk in request_iterator:
                if not file_name:
                    file_name = chunk.file_name
                # Coletando os dados dos chunks
                file_chunks.append(chunk.data)
                # Enviando o chunk para o RabbitMQ
                rabbit_channel.basic_publish(
                    exchange='',
                    routing_key='csv_chunks',
                    body=chunk.data
                )

            # Enviando o marcador de fim de arquivo para o RabbitMQ
            rabbit_channel.basic_publish(
                exchange='',
                routing_key='csv_chunks',
                body="__EOF__"
            )

            # Combinando todos os chunks em um único objeto bytes
            file_content = b"".join(file_chunks)
            file_path = os.path.join(MEDIA_PATH, file_name)

            # Salvando o arquivo completo no diretório configurado
            with open(file_path, "wb") as f:
                f.write(file_content)

            return server_services_pb2.SendFileChunksResponse(
                success=True,
                message='File imported'
            )

        except Exception as e:
            logger.error(f"Error: {str(e)}", exc_info=True)
            return server_services_pb2.SendFileChunksResponse(
                success=False,
                message=str(e)
            )    

    def create_tables(self, cursor):
        """Create necessary relational tables."""
        queries = [
            """
            CREATE TABLE IF NOT EXISTS regions (
                id SERIAL PRIMARY KEY,
                region_name VARCHAR(50) UNIQUE
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS states (
                id SERIAL PRIMARY KEY,
                state_name VARCHAR(50) UNIQUE,
                region_id INT REFERENCES regions(id)
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS cities (
                id SERIAL PRIMARY KEY,
                city_name VARCHAR(50),
                state_id INT REFERENCES states(id),
                latitude FLOAT,
                longitude FLOAT,
                UNIQUE (city_name, state_id)
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS customers (
                id SERIAL PRIMARY KEY,
                customer_id VARCHAR(20) UNIQUE,
                customer_name VARCHAR(100),
                segment VARCHAR(50)
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS products (
                id SERIAL PRIMARY KEY,
                product_id VARCHAR(20) UNIQUE,
                category VARCHAR(50),
                sub_category VARCHAR(50),
                product_name VARCHAR(255)
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS orders (
                id SERIAL PRIMARY KEY,
                order_id VARCHAR(20),
                order_date DATE,
                ship_date DATE,
                ship_mode VARCHAR(50),
                customer_id INT REFERENCES customers(id),
                city_id INT REFERENCES cities(id),
                product_id INT REFERENCES products(id),
                returned VARCHAR(10),
                sales FLOAT,
                quantity INT,
                discount FLOAT,
                profit FLOAT,
                UNIQUE (order_id, product_id)
            );
            """
        ]

        for query in queries:
            cursor.execute(query)

    def insert_data(self, cursor, row):
        """Insert data into the appropriate tables."""
        # Insert into regions table
        cursor.execute("INSERT INTO regions (region_name) VALUES (%s) ON CONFLICT (region_name) DO NOTHING RETURNING id;", (row['Region'],))
        region_id = cursor.fetchone()[0] if cursor.rowcount > 0 else self.get_id(cursor, "regions", "region_name", row['Region'])

        # Insert into states table
        cursor.execute("INSERT INTO states (state_name, region_id) VALUES (%s, %s) ON CONFLICT (state_name) DO NOTHING RETURNING id;", (row['State'], region_id))
        state_id = cursor.fetchone()[0] if cursor.rowcount > 0 else self.get_id(cursor, "states", "state_name", row['State'])

        # Validate latitude and longitude
        latitude = float(row['latitude']) if row['latitude'] and row['latitude'].strip() else None
        longitude = float(row['longitude']) if row['longitude'] and row['longitude'].strip() else None

        # Insert into cities table with latitude and longitude
        cursor.execute("""
            INSERT INTO cities (city_name, state_id, latitude, longitude)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (city_name, state_id) DO NOTHING RETURNING id;
        """, (row['City'], state_id, latitude, longitude))
        city_id = cursor.fetchone()[0] if cursor.rowcount > 0 else self.get_id(cursor, "cities", "city_name", row['City'], "state_id", state_id)

        # Insert into customers table
        cursor.execute("INSERT INTO customers (customer_id, customer_name, segment) VALUES (%s, %s, %s) ON CONFLICT (customer_id) DO NOTHING RETURNING id;", (row['Customer ID'], row['Customer Name'], row['Segment']))
        customer_id = cursor.fetchone()[0] if cursor.rowcount > 0 else self.get_id(cursor, "customers", "customer_id", row['Customer ID'])

        # Insert into products table
        cursor.execute("INSERT INTO products (product_id, category, sub_category, product_name) VALUES (%s, %s, %s, %s) ON CONFLICT (product_id) DO NOTHING RETURNING id;", (row['Product ID'], row['Category'], row['Sub-Category'], row['Product Name']))
        product_id = cursor.fetchone()[0] if cursor.rowcount > 0 else self.get_id(cursor, "products", "product_id", row['Product ID'])

        # Insert into orders table
        cursor.execute("""
            INSERT INTO orders (order_id, order_date, ship_date, ship_mode, customer_id, city_id, product_id, returned, sales, quantity, discount, profit)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (order_id, product_id) DO NOTHING;
        """, (row['Order ID'], row['Order Date'], row['Ship Date'], row['Ship Mode'], customer_id, city_id, product_id, row['Returned'], row['Sales'], row['Quantity'], row['Discount'], row['Profit']))

    def get_id(self, cursor, table, column, value, additional_column=None, additional_value=None):
        """Retrieve an ID from a table based on column value."""
        if additional_column and additional_value:
            cursor.execute(f"SELECT id FROM {table} WHERE {column} = %s AND {additional_column} = %s;", (value, additional_value))
        else:
            cursor.execute(f"SELECT id FROM {table} WHERE {column} = %s;", (value,))
        return cursor.fetchone()[0]

class XMLQueryService(server_services_pb2_grpc.XMLQueryServiceServicer):
    def __init__(self, base_directory="../app/media/"):
        """
        Inicializa o serviço com um diretório base para resolver caminhos relativos.
        """
        self.base_directory = base_directory

    def QueryXML(self, request, context):
        """Executa uma consulta XPath em um arquivo XML especificado no volume do container Docker."""
        try:
            # Construir e validar o caminho completo do arquivo XML
            xml_path = request.xml_path
            if not os.path.isabs(xml_path):
                # Converter caminho relativo para absoluto baseado no diretório base
                xml_path = os.path.join(self.base_directory, xml_path)

            # Normalizar o caminho para evitar ataques de travessia de diretório
            xml_path = os.path.normpath(xml_path)

            # Garantir que o caminho ainda esteja dentro do diretório base
            if not xml_path.startswith(self.base_directory):
                return server_services_pb2.QueryResponse(
                    results=[],
                    error="Acesso ao caminho especificado não é permitido."
                )

            # Ler o conteúdo do arquivo XML
            try:
                with open(xml_path, 'r', encoding='utf-8') as f:
                    xml_content = f.read()
            except FileNotFoundError:
                return server_services_pb2.QueryResponse(
                    results=[],
                    error=f"Arquivo não encontrado no caminho: {xml_path}"
                )
            except IOError as e:
                return server_services_pb2.QueryResponse(
                    results=[],
                    error=f"Erro ao acessar o arquivo: {e}"
                )

            # Parsear o conteúdo do XML
            try:
                tree = etree.fromstring(xml_content)
            except etree.XMLSyntaxError as e:
                return server_services_pb2.QueryResponse(
                    results=[],
                    error=f"Erro de sintaxe ao parsear o XML: {e}"
                )

            # Executar a consulta XPath
            results = tree.xpath(request.xquery_query)

            # Processar os resultados
            serialized_results = []
            for result in results:
                if isinstance(result, etree._Element):  # Caso o resultado seja um elemento XML
                    # Serialize o elemento XML com indentação e sem caracteres '\n' extra
                    serialized_results.append(
                        etree.tostring(result, pretty_print=True, encoding="unicode").strip()
                    )
                else:  # Caso seja outro tipo (string, número, etc.)
                    serialized_results.append(str(result))

            # Retornar os resultados
            return server_services_pb2.QueryResponse(
                results=serialized_results,
                error=""
            )
        except Exception as e:
            return server_services_pb2.QueryResponse(
                results=[],
                error=f"Ocorreu um erro durante a consulta XPath: {e}"
            )

def serve():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    server_services_pb2_grpc.add_SendFileServiceServicer_to_server(SendFileService(), server)
    server_services_pb2_grpc.add_XMLQueryServiceServicer_to_server(XMLQueryService(), server)
    server.add_insecure_port(f'[::]:{GRPC_SERVER_PORT}')
    server.start()
    server.wait_for_termination()

if __name__ == '__main__':
    serve()
