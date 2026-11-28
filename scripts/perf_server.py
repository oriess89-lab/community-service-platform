"""仅性能环境的本地Waitress，独立进程/线程，不修改全局MySQL设置。"""
from pathlib import Path
from dotenv import load_dotenv
from waitress import serve
from app import create_app
from app.persistence import checked_engine

load_dotenv(Path(__file__).resolve().parents[1]/'.env',override=False)
engine=checked_engine('performance');engine.dispose()
app=create_app({'APP_ENV':'performance','TESTING':False,'SQLALCHEMY_ENGINE_OPTIONS':{
    'pool_pre_ping':True,'isolation_level':'READ COMMITTED','hide_parameters':True,'pool_size':64,'max_overflow':0}})
if app.config['SQLALCHEMY_DATABASE_URI'] is None:raise RuntimeError('Missing performance database')
serve(app,host='127.0.0.1',port=5065,threads=32,connection_limit=1000)
